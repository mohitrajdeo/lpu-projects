"""
Train both Machine Learning (Random Forest) and Deep Learning (PyTorch MLP)
software defect classifiers on data/code_metrics_defects.csv.
"""

import json
import os
import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from torch.utils.data import DataLoader, TensorDataset

FEATURES = [
    "loc",
    "cyclomatic_complexity",
    "halstead_volume",
    "ast_depth",
    "parameter_count",
]
TARGET = "defect_severity"


class DefectNeuralNet(nn.Module):
    """Deep Learning MLP with BatchNorm and Dropout for 3-class defect severity."""

    def __init__(self, in_features: int = 5, num_classes: int = 3):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(64, 32),
            nn.BatchNorm1d(32),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def train_all():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    data_path = os.path.join(base_dir, "data", "code_metrics_defects.csv")
    models_dir = os.path.join(base_dir, "models")
    os.makedirs(models_dir, exist_ok=True)

    df = pd.read_csv(data_path)
    X = df[FEATURES].values.astype(np.float32)
    y = df[TARGET].values.astype(np.int64)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 1. Train Random Forest (ML)
    rf = RandomForestClassifier(n_estimators=120, random_state=42)
    rf.fit(X_train, y_train)
    rf_preds = rf.predict(X_test)
    rf_acc = round(float(accuracy_score(y_test, rf_preds)), 4)
    rf_f1 = round(float(f1_score(y_test, rf_preds, average="weighted")), 4)
    joblib.dump(rf, os.path.join(models_dir, "code_defect_classifier.pkl"))

    # 2. Train PyTorch Deep Learning MLP (DL)
    torch.manual_seed(42)
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train).astype(np.float32)
    X_test_scaled = scaler.transform(X_test).astype(np.float32)

    train_ds = TensorDataset(torch.from_numpy(X_train_scaled), torch.from_numpy(y_train))
    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True)

    dl_model = DefectNeuralNet(in_features=len(FEATURES), num_classes=3)
    optimizer = torch.optim.AdamW(dl_model.parameters(), lr=3e-3, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()

    dl_model.train()
    for _epoch in range(45):
        for xb, yb in train_loader:
            optimizer.zero_grad()
            logits = dl_model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()

    dl_model.eval()
    with torch.no_grad():
        test_logits = dl_model(torch.from_numpy(X_test_scaled))
        dl_preds = test_logits.argmax(dim=1).numpy()

    dl_acc = round(float(accuracy_score(y_test, dl_preds)), 4)
    dl_f1 = round(float(f1_score(y_test, dl_preds, average="weighted")), 4)

    torch.save(
        {
            "state_dict": dl_model.state_dict(),
            "scaler_mean": scaler.mean_.tolist(),
            "scaler_scale": scaler.scale_.tolist(),
            "features": FEATURES,
        },
        os.path.join(models_dir, "defect_nn.pt"),
    )

    metrics = {
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "random_forest": {"accuracy": rf_acc, "weighted_f1": rf_f1, "estimators": 120},
        "pytorch_mlp": {"accuracy": dl_acc, "weighted_f1": dl_f1, "architecture": "5->64->32->16->3"},
    }
    with open(os.path.join(models_dir, "model_metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)

    print("Training complete:", json.dumps(metrics, indent=2))


if __name__ == "__main__":
    train_all()
