import numpy as np
import pandas as pd

from app.config import COLUMNS, PRODUCT_CATALOG, RAW_DIR, RAW_TRANSACTIONS_PATH


def generate_transactions(n_customers: int = 1500, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    end_date = pd.Timestamp("2026-12-01")
    start_date = end_date - pd.Timedelta(days=540)  # ~18 months
    cutoff_date = end_date - pd.Timedelta(days=90)

    segments = rng.choice(
        ["loyal", "at_risk", "vip", "new_low"],
        size=n_customers,
        p=[0.50, 0.25, 0.15, 0.10],
    )
    channels = ["Mobile App", "Web", "Branch", "ATM"]
    catalog_products = list(PRODUCT_CATALOG.keys())

    rows = []
    txn_counter = 1

    for idx, seg in enumerate(segments, start=1):
        cust_id = f"CUST_{idx:04d}"

        if seg == "vip":
            tenure = int(rng.integers(36, 120))
            tickets = int(rng.choice([0, 1, 2, 3], p=[0.6, 0.25, 0.1, 0.05]))
            base_txns = int(rng.integers(24, 55))
            mean_amt = rng.uniform(450, 1800)
            drop_prob = 0.18 if tickets >= 2 else 0.08
            prod_probs = [0.75, 0.70, 0.65, 0.25, 0.15]
        elif seg == "at_risk":
            tenure = int(rng.integers(6, 72))
            tickets = int(rng.integers(2, 7))
            base_txns = int(rng.integers(8, 24))
            mean_amt = rng.uniform(80, 420)
            drop_prob = 0.72
            prod_probs = [0.25, 0.30, 0.08, 0.20, 0.35]
        elif seg == "new_low":
            tenure = int(rng.integers(1, 12))
            tickets = int(rng.choice([0, 1, 2], p=[0.65, 0.25, 0.10]))
            base_txns = int(rng.integers(3, 12))
            mean_amt = rng.uniform(25, 140)
            drop_prob = 0.35
            prod_probs = [0.15, 0.20, 0.02, 0.10, 0.10]
        else:  # loyal
            tenure = int(rng.integers(12, 96))
            tickets = int(rng.choice([0, 1, 2], p=[0.72, 0.22, 0.06]))
            base_txns = int(rng.integers(16, 40))
            mean_amt = rng.uniform(120, 520)
            drop_prob = 0.06
            prod_probs = [0.55, 0.50, 0.20, 0.22, 0.18]

        is_churning = rng.random() < drop_prob
        cust_products = ["Core Checking"] + [
            p for p, prob in zip(catalog_products, prod_probs) if rng.random() < prob
        ]
        cust_channel_weights = (
            [0.55, 0.25, 0.10, 0.10] if seg != "vip" else [0.40, 0.35, 0.20, 0.05]
        )

        # Generate dates across observation + outcome window
        total_days = (end_date - start_date).days
        if is_churning:
            # Activity concentrated earlier, tapering off before or early in outcome window
            active_span = int(
                rng.integers(240, max(241, (cutoff_date - start_date).days))
            )
            day_offsets = rng.integers(0, active_span, size=base_txns)
        else:
            day_offsets = rng.integers(0, total_days + 1, size=base_txns)

        day_offsets = np.sort(day_offsets)

        for d in day_offsets:
            txn_date = start_date + pd.Timedelta(days=int(d))
            # At-risk / churning customers also show declining spend over time
            decay = (
                0.65
                if (is_churning and txn_date > start_date + pd.Timedelta(days=270))
                else 1.0
            )
            amount = round(float(rng.gamma(shape=2.2, scale=mean_amt / 2.2) * decay), 2)
            amount = max(5.0, amount)

            rows.append(
                {
                    COLUMNS["transaction_id"]: f"TXN_{txn_counter:06d}",
                    COLUMNS["customer_id"]: cust_id,
                    COLUMNS["transaction_date"]: txn_date.strftime("%Y-%m-%d"),
                    COLUMNS["amount"]: amount,
                    COLUMNS["product"]: rng.choice(cust_products),
                    COLUMNS["channel"]: rng.choice(channels, p=cust_channel_weights),
                    COLUMNS["tenure_months"]: tenure,
                    COLUMNS["support_tickets"]: tickets,
                }
            )
            txn_counter += 1

    df = pd.DataFrame(rows)
    return df.sort_values(
        [COLUMNS["transaction_date"], COLUMNS["customer_id"]]
    ).reset_index(drop=True)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    df = generate_transactions()
    df.to_csv(RAW_TRANSACTIONS_PATH, index=False)
    print(
        f"Saved {len(df):,} transactions for "
        f"{df[COLUMNS['customer_id']].nunique():,} customers -> {RAW_TRANSACTIONS_PATH}"
    )


if __name__ == "__main__":
    main()
