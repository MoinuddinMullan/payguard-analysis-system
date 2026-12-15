"""Preprocessing ColumnTransformer builders (fit on training split only, §7.4–§7.5)."""

from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, StandardScaler

from app.ml.feature_engineering import CATEGORICAL_FEATURES, NUMERIC_FEATURES


def build_preprocessor(*, scale_numeric: bool = False, robust: bool = False) -> ColumnTransformer:
    num_steps: list[tuple[str, object]] = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scale", RobustScaler() if robust else StandardScaler()))

    cat_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("numeric", Pipeline(num_steps), NUMERIC_FEATURES),
            ("categorical", cat_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )
