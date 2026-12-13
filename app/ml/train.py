"""Train the TF-IDF + LogisticRegression SMS/WhatsApp scam classifier."""

from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

DATA_DIR = Path(__file__).resolve().parent / "data"
CSV_PATH = DATA_DIR / "sms_spam_collection.csv"
MODEL_PATH = Path(__file__).resolve().parent / "model.joblib"
METRICS_PATH = Path(__file__).resolve().parent / "metrics.json"

UCI_URLS = [
    "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip",
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00228/smsspamcollection.zip",
]

# ~60 hand-written scam examples (English + Roman Urdu) covering common SMS/WhatsApp frauds.
EXTRA_SCAMS = [
    # Fake BISP / Ehsaas / Benazir Income Support (10)
    "Mubarak ho! Apka Benazir Income Support 25000 rupay manzoor ho gaya hai. Raqam hasil karne ke liye 8171 par apna CNIC aur OTP bhejein.",
    "BISP Ehsaas Program: Aap ke khata mein Rs 14,500 transfer hone wale hain. Tasdeeq ke liye is link par click karein http://bisp-claim-pk.xyz",
    "Ehsaas Rashan Program mein aapka naam aa gaya hai. Registration fee Rs 500 Easypaisa number 0301-8899112 par bhejein aur 25000 payein.",
    "Urgent BISP Alert: Apki qist rok di gayi hai. Turant verify karne ke liye apna CNIC aur bank PIN reply karein.",
    "Benazir Kafalat 2026: Congratulations! You qualified for Rs 25,000 relief fund. Claim today at http://ehsaas-portal.top/verify",
    "Assalam o Alaikum, BISP office se baat kar raha hoon. Aapka 18000 ka check tayyar hai, OTP code batayein taake raqam bhej sakein.",
    "Ehsaas Taleemi Wazaif: Aapke bachon ka wazifa Rs 12000 aa gaya hai. Abhi 0345-1122334 par call kar ke apni details confirm karein.",
    "Govt of Pakistan Relief: Apko 20,000 imdad mili hai. Receive karne ke liye http://gov-imdad-pk.club par form fill karein.",
    "BISP Verification: Aapka CNIC block hone wala hai, imdad jari rakhne ke liye apna Easypaisa MPIN aur OTP share karein.",
    "Mubarak! Ehsaas Emergency Cash Rs 15000 aapke mobile account mein bheja ja raha hai, confirmation code batayein.",
    # Fake Easypaisa / JazzCash / Bank "account blocked" & OTP theft (12)
    "Easypaisa Alert: Aapka account mashkook sargarmi ki wajah se block kar diya gaya hai. Kholne ke liye 0312-9988776 par call karein aur OTP batayein.",
    "JazzCash Security: Your JazzCash wallet will be suspended in 2 hours. Verify MPIN immediately at http://jazzcash-verify.xyz",
    "HBL Bank Notice: Dear customer, your ATM card is blocked due to incomplete biometric. Send your 4-digit PIN and CNIC to reactivate.",
    "Meezan Bank Alert: Aapke account se Rs 45,000 nikalne ki koshish hui hai. Rokne ke liye abhi aaya hua 6-digit OTP forward karein.",
    "UBL Digital: Urgent! Your bank account is temporarily locked. Click http://ubl-secure-login.top within 1 hour to restore access.",
    "SadaPay Support: Hum aapka account upgrade kar rahe hain. Apni app par aaya verification code humein WhatsApp par bhejein.",
    "Dear Easypaisa user, aapke account mein ghalti se Rs 10,000 aa gaye hain. Meherbani kar ke wapas 0333-4455667 par bhejein.",
    "JazzCash Helpline: Apke JazzCash ki limit barha di gayi hai, tasdeeq ke liye *786# dial kar ke humara agent code lagayein aur OTP batayein.",
    "MCB Bank Warning: Your account will be permanently closed today unless you update your KYC at http://mcb-kyc-update.info",
    "Allied Bank: Aapka debit card expire ho gaya hai. Naya card lene ke liye apna card number aur CVV reply karein.",
    "Raast ID Alert: Your Raast payment of Rs 50,000 is on hold. Confirm your bank password to release funds immediately.",
    "Bank Alfalah Security: Suspicious login detected. Share the OTP received on your phone to cancel the unauthorized transfer.",
    # Prize / Lottery / Jeeto Pakistan (10)
    "Mubarak ho! Jeeto Pakistan mein aapka 10 Lakh rupay aur Honda Civic inaam nikla hai. Tax ke Rs 5000 bhej kar inaam hasil karein.",
    "CONGRATULATIONS! Your mobile number won $50,000 in the WhatsApp International Lucky Draw. Contact claims@win-prize-global.xyz",
    "KBC Lottery Winner! Aapne jeeta hai Rs 25 Lakh. Inaam lene ke liye hamare manager Rana Pratap ko 0300-7766554 par call karein.",
    "Daraz Anniversary Spin: You won an iPhone 16 Pro Max! Pay Rs 999 shipping fee here to claim: http://daraz-gift-claim.top",
    "Jazz 4G Lucky Draw: Aapka number Rs 5 Lakh ke inaam ke liye select hua hai. Processing charges Rs 1500 JazzCash karein.",
    "WINNER NOTICE: You have been selected for a Rs 1,000,000 Ramadan Bumper Prize. Reply with full name, CNIC, and bank account.",
    "Telenor Jeeto Offer: Aapko 50GB free internet aur Rs 50,000 cash inaam mila hai! Click http://telenor-bonus-pk.xyz",
    "Amazon Reward Program: Claim your free $500 gift voucher before midnight at http://amzn-rewards-claim.club/win",
    "Zong Eid Mubarak Offer: Apko Rs 30,000 inaam laga hai, claim karne ke liye apna Easypaisa PIN code confirm karein.",
    "Congratulations! Your WhatsApp number won the UK Mega Lottery £100,000. Send bank details to claim your prize.",
    # Fake jobs / work from home / task scams (10)
    "Ghar baithe rozana Rs 3,000 se 8,000 kamayein! Sirf YouTube videos like karein. Join karne ke liye WhatsApp karein http://wa.me/923001234567",
    "Part-time Online Job: Earn $150/day rating products from home. No experience needed! Register with Rs 2000 deposit.",
    "Urgent Hiring! Amazon remote data entry job, salary Rs 90,000/month. Pay Rs 1,500 registration fee to start today.",
    "Asalam o Alaikum, hamari company mein part-time typing job hai, daily payment Easypaisa mein milegi. Shuru karne ke liye Rs 1000 fee bhejein.",
    "Make money on Telegram! Complete 5 simple tasks and earn Rs 5,000 instantly. Click http://task-earn-fast.xyz",
    "Dubai Visa + Free Ticket Job Offer! Packing helper salary 2800 AED. Send passport scan and Rs 15,000 processing fee today.",
    "Work from mobile 1 hour daily and earn Rs 50,000 weekly! Guaranteed income. Message now to activate your VIP task account.",
    "Daraz Seller Support Hiring: Earn Rs 4,000 daily by clicking product links. Deposit Rs 3,000 first to unlock commissions.",
    "Saudi Arabia Driver Job Urgent! Free visa, salary 3500 SAR. Medical fee Rs 8000 abhi JazzCash karein seat pakki karne ke liye.",
    "Freelance Typing Work: Type 20 pages and get Rs 25,000! Security deposit Rs 1200 refundable after first project.",
    # Crypto / investment / loan scams (9)
    "Guaranteed 300% profit in 24 hours! Invest Rs 10,000 in our Halal Crypto Trading pool and withdraw Rs 40,000 tomorrow.",
    "Bitcoin VIP Signal Group: Turn $100 into $2,500 in 3 days! Zero risk, 100% guaranteed returns. Join http://crypto-profit-vip.top",
    "Instant Loan bina kisi zamaanat ke! Rs 50,000 se 5 Lakh tak qarz sirf 10 minute mein. Abhi app install karein http://fast-loan-pk.xyz",
    "Barwaqt / EasyLoan Special: Aapka Rs 100,000 loan approve ho gaya hai. Release karwane ke liye Rs 2,500 insurance fee ada karein.",
    "Forex Automated Bot: Earn passive daily ROI of 15% automatically! Send USDT to our wallet to start earning today.",
    "Sood se pak asaan qarz! Ghar ya karobar ke liye 10 Lakh rupay hasil karein, processing fee Rs 3000 JazzCash par bhejein.",
    "Double your money scheme! Send Rs 5,000 to our investment desk and receive Rs 10,000 back within 2 hours guaranteed.",
    "Elon Musk Crypto Giveaway: Send 0.05 BTC and receive 0.5 BTC back immediately at http://musk-btc-double.xyz",
    "Urgent Loan Approval: Your CNIC is pre-approved for Rs 200,000 cash loan. Share bank login to receive instant transfer.",
    # Courier / customs / utility / telecom impersonation (9)
    "TCS Express: Your parcel is held at customs due to unpaid fee of Rs 450. Pay immediately at http://tcs-customs-pay.xyz or it will be returned.",
    "Pakistan Post Alert: Aapka international parcel ruk gaya hai, address update aur Rs 300 duty pay karne ke liye link kholein http://pkpost-track.top",
    "Leopards Courier: Failed delivery attempt #2. Confirm your CNIC and pay Rs 250 redelivery charge at http://leopards-reschedule.info",
    "Customs Department Notice: Your overseas gift box contains valuables; pay Rs 18,000 clearance tax via Easypaisa within 6 hours.",
    "LESCO / K-Electric Warning: Aapka bijli ka bill ada nahi hua, aaj raat 9 baje meter kat diya jayega. Turant 0321-5544332 par rabta karein.",
    "PTA Device Block Alert: Your phone IMEI will be blocked in 24 hours for non-payment of tax. Verify at http://pta-dirbs-verify.xyz",
    "DHL Express: Parcel #PK8841 requires customs clearance payment of $12. Click http://dhl-fee-clear.top to avoid legal action.",
    "Sui Gas Bill Alert: Final notice before disconnection! Pay Rs 4,200 to our billing agent JazzCash immediately.",
    "NADRA Verification: Aapka shanakhti card expire hone wala hai, turant renew karne ke liye http://nadra-id-renew.xyz par apni info darj karein.",
]

# ~30 normal / legitimate messages (English + Roman Urdu).
EXTRA_NORMAL = [
    # Family / everyday chat (English + Roman Urdu) (12)
    "Assalam o Alaikum bhai, ghar kab tak pohncho ge? Ammi khane par intezar kar rahi hain.",
    "Hey, are we still meeting at 6pm near Liberty Market? Let me know when you leave.",
    "Yar kal subah 9 baje office meeting hai, presentation slides check kar lena please.",
    "Ammi ne kaha hai aate hue 2 kilo doodh aur double roti lete aana.",
    "Happy birthday! Allah aapko hamesha khush aur sehatmand rakhe. Party kab de rahe ho?",
    "I reached home safely. Thanks for dropping me off, talk to you tomorrow morning.",
    "Bhai aaj match dekhne aao ge mere ghar? Chai aur samosay ready hain.",
    "Can you send me the PDF notes from today's lecture when you get free?",
    "Kal Mausam kafi kharab tha lekin ab dhoop nikal aayi hai, hum park ja rahe hain.",
    "Sorry I missed your call, I was in a doctor's appointment. Will call back in 20 mins.",
    "Chacha jaan ki tabiyat ab behtar hai, hospital se aaj sham discharge ho jayenge.",
    "Please pick up Ali from school at 1:30 PM today, I am stuck in traffic.",
    # Legitimate delivery updates (6)
    "TCS: Your shipment #778291045 is out for delivery today. Our rider will contact you before arrival.",
    "Daraz Update: Your order #19482736 has been delivered and signed for at reception. Thank you for shopping!",
    "Leopards Courier: Your parcel from Lahore has arrived at Islamabad hub and will be delivered tomorrow.",
    "Foodpanda: Your rider Hassan is 5 minutes away with your order. Please keep cash ready if COD.",
    "Careem: Your captain Ahmed is arriving in a white Suzuki Alto (ABC-123).",
    "Pakistan Post: Registered parcel RP441928PK has been dispatched from Karachi GPO.",
    # Legitimate bank OTP / transaction alerts (NEVER share OTP) (6)
    "HBL: Your OTP for online transaction of Rs 2,500 at Daraz is 482910. NEVER share this OTP with anyone, not even bank staff.",
    "Meezan Bank: Rs 3,200 debited from A/C **4421 at PSO Fuel on 11-Dec. Available balance: Rs 41,850.",
    "Easypaisa: You have received Rs 5,000 from 0300XXXX123. Your new balance is Rs 12,400. Helpline: 3737.",
    "JazzCash: Your login OTP is 918273. Do NOT share this code with anyone. JazzCash never calls to ask for PIN or OTP.",
    "UBL: Salary of Rs 85,000 has been credited to your account ending 8812. Thank you for banking with UBL.",
    "NADRA: Your token #4412 is ready at Mega Center Gulberg. Please bring original CNIC for verification.",
    # Reminders / appointments / utility notices (6)
    "Reminder: Your dentist appointment with Dr. Sana is scheduled for tomorrow at 4:00 PM.",
    "Your Jazz monthly Super Duper package has been renewed. Dial *111# to check remaining MBs and minutes.",
    "University Notice: Mid-term exam schedule has been uploaded to the student portal. Good luck!",
    "Electricity Bill Info: Your LESCO bill for Dec is Rs 6,420. Due date is 22-Dec. Pay via your banking app.",
    "Gym Membership: Hi Saad, your monthly membership expires in 5 days. Visit the front desk whenever convenient.",
    "Flight PK-302 from Karachi to Lahore is on time. Boarding starts at Gate 4 at 19:30.",
]


def download_uci_dataset(dest_csv: Path) -> pd.DataFrame:
    """Download UCI SMS Spam Collection zip and save normalized CSV, or load committed CSV."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None

    for url in UCI_URLS:
        try:
            print(f"Downloading UCI SMS Spam Collection from {url} ...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw_bytes = resp.read()
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                target_name = next(
                    (n for n in zf.namelist() if "SMSSpamCollection" in n and not n.endswith("/")),
                    None,
                )
                if not target_name:
                    raise ValueError("SMSSpamCollection file not found in UCI zip archive")
                with zf.open(target_name) as f:
                    lines = f.read().decode("utf-8", errors="replace").splitlines()

            rows = []
            for line in lines:
                parts = line.split("\t", 1)
                if len(parts) == 2:
                    label_str, text = parts[0].strip().lower(), parts[1].strip()
                    if label_str in ("ham", "spam") and text:
                        rows.append({"label": 1 if label_str == "spam" else 0, "text": text})
            df = pd.DataFrame(rows)
            df.to_csv(dest_csv, index=False, encoding="utf-8")
            print(f"Saved {len(df)} UCI rows to {dest_csv}")
            return df
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"Download failed ({exc}); trying fallback...")

    if dest_csv.exists():
        print(f"Using committed dataset copy at {dest_csv}")
        return pd.read_csv(dest_csv)

    raise RuntimeError(f"Could not download UCI dataset and no local copy at {dest_csv}: {last_err}")


def build_pipeline() -> Pipeline:
    """Create word + char n-gram TF-IDF + LogisticRegression pipeline."""
    features = FeatureUnion(
        [
            (
                "word_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=25000,
                    sublinear_tf=True,
                    strip_accents="unicode",
                ),
            ),
            (
                "char_tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=2,
                    max_features=35000,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    return Pipeline(
        [
            ("features", features),
            (
                "clf",
                LogisticRegression(
                    max_iter=1000,
                    C=2.0,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )


def train() -> dict:
    """Train classifier, evaluate on held-out split, and save model + metrics."""
    uci_df = download_uci_dataset(CSV_PATH)
    extra_rows = [{"label": 1, "text": t} for t in EXTRA_SCAMS] + [
        {"label": 0, "text": t} for t in EXTRA_NORMAL
    ]
    extra_df = pd.DataFrame(extra_rows)
    full_df = pd.concat([uci_df, extra_df], ignore_index=True).dropna(subset=["text", "label"])

    X = full_df["text"].astype(str).tolist()
    y = full_df["label"].astype(int).tolist()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    metrics = {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "uci_rows": len(uci_df),
        "extra_scam_rows": len(EXTRA_SCAMS),
        "extra_normal_rows": len(EXTRA_NORMAL),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    joblib.dump(pipeline, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print("\nHeld-out split metrics:")
    for k in ("accuracy", "precision", "recall", "f1", "train_size", "test_size"):
        print(f"  {k}: {metrics[k]}")
    print(f"\nSaved model to {MODEL_PATH}")
    print(f"Saved metrics to {METRICS_PATH}")
    return metrics


if __name__ == "__main__":
    train()
