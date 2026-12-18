import numpy as np
import pandas as pd

from app.config import (
    COLUMNS,
    CUSTOMER_FEATURES_PATH,
    PROCESSED_DIR,
    PRODUCT_CATALOG,
    RAW_TRANSACTIONS_PATH,
)


def product_flag_col(product_name: str) -> str:
    return "has_" + product_name.lower().replace(" ", "_")


def build_customer_features(
    df: pd.DataFrame, reference_date: pd.Timestamp | None = None
) -> pd.DataFrame:
    c_id = COLUMNS["customer_id"]
    c_date = COLUMNS["transaction_date"]
    c_amt = COLUMNS["amount"]
    c_prod = COLUMNS["product"]
    c_chan = COLUMNS["channel"]
    c_ten = COLUMNS["tenure_months"]
    c_tkt = COLUMNS["support_tickets"]

    work = df.copy()
    work[c_date] = pd.to_datetime(work[c_date])
    work = work.dropna(subset=[c_id, c_date, c_amt])
    work = work[work[c_amt] > 0]

    ref = (
        pd.Timestamp(reference_date)
        if reference_date is not None
        else work[c_date].max()
    )
    work = work[work[c_date] <= ref].copy()

    work["days_ago"] = (ref - work[c_date]).dt.days
    work["ym"] = work[c_date].dt.to_period("M")
    work["is_digital"] = work[c_chan].isin(["Mobile App", "Web"]).astype(int)

    w_30 = work[work["days_ago"] <= 30]
    w_90 = work[work["days_ago"] <= 90]
    w_prev_90 = work[(work["days_ago"] > 90) & (work["days_ago"] <= 180)]

    base = (
        work.groupby(c_id)
        .agg(
            last_txn_date=(c_date, "max"),
            txn_count_total=(c_amt, "count"),
            total_spend=(c_amt, "sum"),
            avg_amount=(c_amt, "mean"),
            max_amount=(c_amt, "max"),
            spend_std=(c_amt, "std"),
            active_months=("ym", "nunique"),
            product_count=(c_prod, "nunique"),
            digital_share=("is_digital", "mean"),
            tenure_months=(c_ten, "max"),
            support_tickets=(c_tkt, "max"),
        )
        .reset_index()
    )

    base["recency_days"] = (ref - base["last_txn_date"]).dt.days.astype(int)
    base["spend_std"] = base["spend_std"].fillna(0.0)
    base = base.drop(columns=["last_txn_date"])

    # Recent vs prior window counts & spend
    c30 = w_30.groupby(c_id)[c_amt].count().rename("txn_count_30d")
    c90 = w_90.groupby(c_id)[c_amt].agg(txn_count_90d="count", spend_90d="sum")
    cp90 = w_prev_90.groupby(c_id)[c_amt].agg(
        txn_count_prev_90d="count", spend_prev_90d="sum"
    )

    features = base.merge(c30, on=c_id, how="left")
    features = features.merge(c90, on=c_id, how="left")
    features = features.merge(cp90, on=c_id, how="left")

    for col in [
        "txn_count_30d",
        "txn_count_90d",
        "txn_count_prev_90d",
        "spend_90d",
        "spend_prev_90d",
    ]:
        features[col] = features[col].fillna(0.0)

    features["freq_ratio_90d"] = (features["txn_count_90d"] + 1.0) / (
        features["txn_count_prev_90d"] + 1.0
    )
    features["spend_ratio_90d"] = (features["spend_90d"] + 1.0) / (
        features["spend_prev_90d"] + 1.0
    )

    # Product ownership flags (used by NBA propensity models)
    prod_pivot = work.assign(owned=1).pivot_table(
        index=c_id, columns=c_prod, values="owned", aggfunc="max", fill_value=0
    )
    for prod_name in PRODUCT_CATALOG:
        flag_col = product_flag_col(prod_name)
        if prod_name in prod_pivot.columns:
            features[flag_col] = (
                features[c_id].map(prod_pivot[prod_name]).fillna(0).astype(int)
            )
        else:
            features[flag_col] = 0

    # Round float columns cleanly
    float_cols = features.select_dtypes(include=[np.floating]).columns
    features[float_cols] = features[float_cols].round(4)

    return features.sort_values(c_id).reset_index(drop=True)


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_df = pd.read_csv(RAW_TRANSACTIONS_PATH)
    features_df = build_customer_features(raw_df)
    features_df.to_parquet(CUSTOMER_FEATURES_PATH, index=False)
    print(
        f"Built {len(features_df):,} customer feature rows "
        f"({features_df.shape[1]} columns) -> {CUSTOMER_FEATURES_PATH}"
    )


if __name__ == "__main__":
    main()
