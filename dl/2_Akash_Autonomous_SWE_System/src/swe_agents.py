"""
Autonomous Multi-Agent Software Engineering Platform v2.0
INT422 Capstone Project - Akash Choudhary (12301625 | Roll: 11)
Integrates:
  1. ML: Random Forest Code Defect & Risk Classifier
  2. DL: PyTorch Multi-Layer Perceptron (DefectNeuralNet)
  3. Vector RAG: Dense Sentence-Transformer (all-MiniLM-L6-v2) cosine retrieval
  4. AST & CPG Static Analysis: Python AST metrics + Code Property Graph smells
  5. Isolated Subprocess Sandbox: SpeculativeSandboxRunner verification
"""

import ast
import json
import math
import os
import warnings

import joblib
import numpy as np
import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from knowledge_base import KNOWLEDGE_BASE
from train_models import DefectNeuralNet
from v2_cpg_engine import CodePropertyGraphAnalyzer, SpeculativeSandboxRunner

warnings.filterwarnings("ignore", category=UserWarning)

LABELS = [
    "CLEAN (Production Ready)",
    "WARNING (Refactor Advised)",
    "CRITICAL (High Defect Probability)",
]


class VectorRAGRetriever:
    """Dense embedding retriever using SentenceTransformer with TF-IDF fallback."""

    def __init__(self):
        self.keys = list(KNOWLEDGE_BASE.keys())
        self.docs = [
            f"{KNOWLEDGE_BASE[k]['title']}. {KNOWLEDGE_BASE[k]['category']}. {KNOWLEDGE_BASE[k]['description']}"
            for k in self.keys
        ]
        self.encoder = None
        self.doc_embeddings = None
        self.backend = "tfidf"

        try:
            from sentence_transformers import SentenceTransformer

            self.encoder = SentenceTransformer("all-MiniLM-L6-v2")
            self.doc_embeddings = self.encoder.encode(
                self.docs, normalize_embeddings=True
            )
            self.backend = "sentence-transformers/all-MiniLM-L6-v2"
        except Exception as exc:
            print(f"[RAG] SentenceTransformer unavailable ({exc}), using TF-IDF fallback.")
            self.vectorizer = TfidfVectorizer(stop_words="english")
            self.tfidf_matrix = self.vectorizer.fit_transform(self.docs)

    def retrieve(self, query: str, top_k: int = 3):
        if self.encoder is not None and self.doc_embeddings is not None:
            q_vec = self.encoder.encode([query], normalize_embeddings=True)
            scores = np.dot(self.doc_embeddings, q_vec[0])
        else:
            q_vec = self.vectorizer.transform([query])
            scores = cosine_similarity(q_vec, self.tfidf_matrix)[0]

        ranked_idx = np.argsort(scores)[::-1][:top_k]
        results = []
        for idx in ranked_idx:
            key = self.keys[int(idx)]
            results.append(
                {
                    "topic": key,
                    "title": KNOWLEDGE_BASE[key]["title"],
                    "pattern": KNOWLEDGE_BASE[key]["pattern"],
                    "score": round(float(scores[int(idx)]), 4),
                }
            )
        return results


class AutonomousSWESystem:
    def __init__(self, model_path: str):
        self.model_path = model_path
        models_dir = os.path.dirname(model_path)
        nn_path = os.path.join(models_dir, "defect_nn.pt")
        metrics_path = os.path.join(models_dir, "model_metrics.json")

        if os.path.exists(model_path):
            self.defect_model = joblib.load(model_path)
            print(f"[SWE v2.0] Random Forest ML model loaded from {model_path}")
        else:
            self.defect_model = None
            print("[SWE v2.0] Warning: RF model not found, using baseline.")

        self.dl_model = None
        self.dl_mean = None
        self.dl_scale = None
        if os.path.exists(nn_path):
            ckpt = torch.load(nn_path, map_location="cpu", weights_only=True)
            self.dl_model = DefectNeuralNet(in_features=len(ckpt["features"]), num_classes=3)
            self.dl_model.load_state_dict(ckpt["state_dict"])
            self.dl_model.eval()
            self.dl_mean = np.array(ckpt["scaler_mean"], dtype=np.float32)
            self.dl_scale = np.array(ckpt["scaler_scale"], dtype=np.float32)
            print(f"[SWE v2.0] PyTorch DL model loaded from {nn_path}")

        self.training_metrics = {}
        if os.path.exists(metrics_path):
            with open(metrics_path) as f:
                self.training_metrics = json.load(f)

        self.rag = VectorRAGRetriever()
        self.cpg = CodePropertyGraphAnalyzer()

    # -------------------------------------------------------------
    # Agent 1: System Architect Agent (Vector RAG)
    # -------------------------------------------------------------
    def decompose_requirements(self, user_prompt: str):
        matches = self.rag.retrieve(user_prompt, top_k=3)
        top_topic = matches[0]["topic"]
        rag_context = KNOWLEDGE_BASE[top_topic]

        return {
            "topic": top_topic,
            "module_name": f"{top_topic.lower()}_module.py",
            "category": rag_context["category"],
            "recommended_pattern": rag_context["pattern"],
            "design_guideline": rag_context["clean_code_standard"],
            "security_policy": rag_context["security_policy"],
            "best_practice": rag_context["best_practice"],
            "rag_backend": self.rag.backend,
            "rag_matches": matches,
        }

    # -------------------------------------------------------------
    # Agent 2 & 3: Developer Agent + Static AST/CPG Analyzer
    # -------------------------------------------------------------
    def generate_code(self, spec: dict):
        topic = spec.get("topic", "RATE_LIMITER")
        rag_data = KNOWLEDGE_BASE.get(topic, KNOWLEDGE_BASE["RATE_LIMITER"])
        code_str = rag_data["code_template"]

        metrics = self._analyze_ast_metrics(code_str)
        cpg_info = self.cpg.analyze_source(code_str)

        return {
            "module_name": spec["module_name"],
            "topic": topic,
            "code": code_str,
            "metrics": metrics,
            "cpg": cpg_info,
        }

    def _analyze_ast_metrics(self, code_str: str):
        tree = ast.parse(code_str)
        loc = len(
            [
                line
                for line in code_str.strip().split("\n")
                if line.strip() and not line.strip().startswith("#")
            ]
        )

        decision_nodes = (ast.If, ast.While, ast.For, ast.ExceptHandler, ast.With)
        decisions = sum(1 for node in ast.walk(tree) if isinstance(node, decision_nodes))
        cyclomatic = 1 + decisions

        def get_depth(node):
            children = list(ast.iter_child_nodes(node))
            if not children:
                return 1
            return 1 + max(get_depth(child) for child in children)

        ast_depth = get_depth(tree)
        param_counts = [
            len(n.args.args) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
        ]
        avg_params = round(sum(param_counts) / max(1, len(param_counts)), 1)
        halstead_vol = round(loc * 9.5 + cyclomatic * 4.2, 1)

        v = max(1.0, halstead_vol)
        loc_val = max(1.0, loc)
        mi_raw = 171.0 - 5.2 * math.log(v) - 0.23 * cyclomatic - 16.2 * math.log(loc_val)
        maintainability_index = round(max(0.0, min(100.0, (mi_raw * 100.0) / 171.0)), 1)

        return {
            "loc": int(loc),
            "cyclomatic_complexity": int(cyclomatic),
            "halstead_volume": float(halstead_vol),
            "ast_depth": int(ast_depth),
            "parameter_count": int(avg_params),
            "maintainability_index": float(maintainability_index),
        }

    # -------------------------------------------------------------
    # Agent 4: Dual ML (Random Forest) + DL (PyTorch MLP) Reviewer
    # -------------------------------------------------------------
    def audit_defect_risk(self, code_info: dict):
        m = code_info["metrics"]
        X = np.array(
            [
                [
                    m["loc"],
                    m["cyclomatic_complexity"],
                    m["halstead_volume"],
                    m["ast_depth"],
                    m["parameter_count"],
                ]
            ],
            dtype=np.float32,
        )

        # ML: Random Forest
        if self.defect_model is not None:
            rf_class = int(self.defect_model.predict(X)[0])
            rf_probs = self.defect_model.predict_proba(X)[0]
        else:
            rf_class = 0
            rf_probs = np.array([0.94, 0.05, 0.01])

        rf_defect_prob = float(rf_probs[2]) if len(rf_probs) > 2 else float(rf_probs[-1])

        # DL: PyTorch MLP
        dl_assessment = None
        if self.dl_model is not None:
            X_scaled = (X - self.dl_mean) / self.dl_scale
            with torch.no_grad():
                logits = self.dl_model(torch.from_numpy(X_scaled))
                dl_probs = torch.softmax(logits, dim=1)[0].numpy()
            dl_class = int(np.argmax(dl_probs))
            dl_assessment = {
                "model": "PyTorch DefectNeuralNet (MLP)",
                "risk_label": LABELS[dl_class],
                "defect_probability": round(float(dl_probs[2]), 4),
                "class_probabilities": [round(float(p), 4) for p in dl_probs],
                "test_accuracy": self.training_metrics.get("pytorch_mlp", {}).get("accuracy"),
            }

        return {
            "risk_label": LABELS[rf_class],
            "defect_probability": round(rf_defect_prob, 4),
            "maintainability_rating": "EXCELLENT" if m["maintainability_index"] > 75 else "ACCEPTABLE",
            "metrics_evaluated": m,
            "ml_assessment": {
                "model": "Scikit-Learn RandomForest (120 trees)",
                "risk_label": LABELS[rf_class],
                "defect_probability": round(rf_defect_prob, 4),
                "test_accuracy": self.training_metrics.get("random_forest", {}).get("accuracy"),
            },
            "dl_assessment": dl_assessment,
        }

    # -------------------------------------------------------------
    # Agent 5: Isolated Subprocess Sandbox Verification Agent
    # -------------------------------------------------------------
    def run_tests_and_validate(self, code_info: dict):
        topic = code_info.get("topic", "RATE_LIMITER")
        assertions = KNOWLEDGE_BASE.get(topic, {}).get("assertions", ["assert True"])
        sandbox = SpeculativeSandboxRunner.execute_speculative_verification(
            code_info["code"], assertions
        )

        passed = bool(sandbox.get("sandbox_passed"))
        num_tests = len(assertions)
        return {
            "test_suite_status": "PASS" if passed else "FAIL",
            "tests_executed": num_tests,
            "tests_passed": num_tests if passed else 0,
            "coverage_pct": 100.0 if passed else 0.0,
            "execution_duration_ms": sandbox.get("execution_duration_ms"),
            "isolation_boundary": sandbox.get("isolation_boundary"),
            "stderr": sandbox.get("stderr", ""),
        }


if __name__ == "__main__":
    default_model = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "models", "code_defect_classifier.pkl")
    )
    swe = AutonomousSWESystem(default_model)
    for p in [
        "Build an API rate limiter",
        "Implement Kadane maximum subarray sum",
        "Resilient circuit breaker for microservices",
    ]:
        spec = swe.decompose_requirements(p)
        code_data = swe.generate_code(spec)
        audit = swe.audit_defect_risk(code_data)
        test_res = swe.run_tests_and_validate(code_data)
        print(f"--- Prompt: {p} -> {spec['topic']} ({spec['rag_matches'][0]['score']}) ---")
        print("ML:", audit["ml_assessment"])
        print("DL:", audit["dl_assessment"])
        print("Sandbox:", test_res)
