"""Small, reproducible predictive baselines for synthetic scheduling experiments.

These models are intentionally not trained on real customer data and are not used
to mutate schedules. A human-approved scheduling workflow remains authoritative.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path


def _dataset(seed: int = 9, rows: int = 1200) -> list[dict]:
    rng = random.Random(seed)
    start = date(2025, 1, 1)
    data = []
    for index in range(rows):
        appliance = rng.choice(["Refrigerator", "Washing machine", "Air conditioner", "Microwave"])
        prior = rng.randint(0, 3)
        lead_days = rng.randint(1, 21)
        hour = rng.choice([9, 11, 13, 15])
        duration = {
            "Refrigerator": 120,
            "Washing machine": 90,
            "Air conditioner": 120,
            "Microwave": 60,
        }[appliance]
        no_show = (
            1
            if (lead_days > 14 and prior >= 2 and rng.random() < 0.62) or rng.random() < 0.08
            else 0
        )
        observed_duration = max(30, int(rng.gauss(duration + 10 * prior, 15)))
        data.append(
            {
                "event_date": (start + timedelta(days=index // 5)).isoformat(),
                "lead_days": lead_days,
                "prior_cancellations": prior,
                "hour": hour,
                "appliance_code": [
                    "Refrigerator",
                    "Washing machine",
                    "Air conditioner",
                    "Microwave",
                ].index(appliance),
                "no_show": no_show,
                "duration_minutes": observed_duration,
            }
        )
    return data


def run_predictive_baselines(seed: int = 9) -> dict:
    try:
        from sklearn.ensemble import (
            GradientBoostingClassifier,
            GradientBoostingRegressor,
            RandomForestClassifier,
            RandomForestRegressor,
        )
        from sklearn.linear_model import LogisticRegression, Ridge
        from sklearn.metrics import (
            accuracy_score,
            brier_score_loss,
            mean_absolute_error,
            mean_squared_error,
            roc_auc_score,
        )
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:  # pragma: no cover - optional ML extra
        return {"status": "unavailable", "reason": str(exc)}

    rows = _dataset(seed=seed)
    fingerprint = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    cutoff = rows[int(len(rows) * 0.75)]["event_date"]
    train = [row for row in rows if row["event_date"] < cutoff]
    test = [row for row in rows if row["event_date"] >= cutoff]
    features = ["lead_days", "prior_cancellations", "hour", "appliance_code"]
    x_train = [[row[key] for key in features] for row in train]
    x_test = [[row[key] for key in features] for row in test]
    y_train = [row["no_show"] for row in train]
    y_test = [row["no_show"] for row in test]
    classifiers = {
        "logistic_regression": make_pipeline(
            StandardScaler(), LogisticRegression(random_state=seed, max_iter=500)
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=80, random_state=seed, min_samples_leaf=3
        ),
        "gradient_boosting": GradientBoostingClassifier(
            random_state=seed, n_estimators=80, max_depth=2
        ),
    }
    classification = {}
    for name, model in classifiers.items():
        model.fit(x_train, y_train)
        probabilities = model.predict_proba(x_test)[:, 1]
        predictions = (probabilities >= 0.5).astype(int)
        classification[name] = {
            "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, probabilities)), 4),
            "brier": round(float(brier_score_loss(y_test, probabilities)), 4),
            "positive_rate": round(float(sum(predictions) / len(predictions)), 4),
        }
    duration_features = ["lead_days", "prior_cancellations", "hour", "appliance_code"]
    dx_train = [[row[key] for key in duration_features] for row in train]
    dx_test = [[row[key] for key in duration_features] for row in test]
    dy_train = [row["duration_minutes"] for row in train]
    dy_test = [row["duration_minutes"] for row in test]
    regressors = {
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "random_forest": RandomForestRegressor(
            n_estimators=80, random_state=seed, min_samples_leaf=3
        ),
        "gradient_boosting": GradientBoostingRegressor(
            random_state=seed, n_estimators=80, max_depth=2
        ),
    }
    regression = {}
    baseline = sum(dy_train) / len(dy_train)
    for name, model in regressors.items():
        model.fit(dx_train, dy_train)
        predictions = model.predict(dx_test)
        regression[name] = {
            "mae": round(float(mean_absolute_error(dy_test, predictions)), 4),
            "rmse": round(float(mean_squared_error(dy_test, predictions) ** 0.5), 4),
        }
    regression["train_mean_baseline"] = {
        "mae": round(float(mean_absolute_error(dy_test, [baseline] * len(dy_test))), 4),
        "rmse": round(float(mean_squared_error(dy_test, [baseline] * len(dy_test)) ** 0.5), 4),
    }
    return {
        "status": "measured",
        "dataset": {
            "rows": len(rows),
            "train_rows": len(train),
            "test_rows": len(test),
            "sha256": fingerprint,
            "label_status": "synthetic_generated",
        },
        "split": {"method": "temporal", "cutoff": cutoff},
        "classification": classification,
        "duration_regression": regression,
        "limitations": [
            "Synthetic experiments only; no real-world appliance prediction claim.",
            "Features omit customer PII and are not a production decision signal.",
        ],
    }


def write_ml_artifact(result: dict, path: str = "docs/evidence/milestone9-ml.json") -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n")


def track_mlflow(
    result: dict, experiment: str = "serviceops-ai-milestone9"
) -> dict[str, str | bool]:
    """Track one local run when MLflow is installed; never sends data remotely."""
    try:
        import mlflow

        # SQLite keeps the run local and works with current MLflow versions;
        # no remote tracking server or customer data is used.
        mlflow.set_tracking_uri("sqlite:///data/mlflow.db")
        mlflow.set_experiment(experiment)
        with mlflow.start_run() as run:
            mlflow.log_param(
                "dataset_status", result.get("dataset", {}).get("label_status", "unknown")
            )
            mlflow.log_param("split", result.get("split", {}).get("method", "unknown"))
            for model, metrics in result.get("classification", {}).items():
                for metric, value in metrics.items():
                    if isinstance(value, (int, float)):
                        mlflow.log_metric(f"classification.{model}.{metric}", value)
            mlflow.log_dict(result, "result.json")
            return {
                "tracked": True,
                "run_id": run.info.run_id,
                "tracking_uri": "sqlite:///data/mlflow.db",
            }
    except (ImportError, OSError, RuntimeError) as exc:
        return {"tracked": False, "reason": str(exc)}
