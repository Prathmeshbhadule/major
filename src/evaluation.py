"""
ForestGuard AI - System Evaluation & Demonstration Verification Engine
Module 7: Model Performance Metrics, Precision-Recall Validation,
Feature Importance Plots, Risk vs. Observed Loss Comparison, and Historical Replay.
"""

import os
import json
import logging
from typing import Dict, Any, Optional, Tuple, List
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_curve, roc_curve

logger = logging.getLogger("ForestGuard.Evaluation")


class SystemEvaluator:
    """
    Evaluates both the change-detection pipeline and the machine-learning risk model.
    Generates publication-quality charts and an executive evaluation report.
    """

    def __init__(self, output_dir: str = "outputs/reports"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def evaluate_detection_against_ground_truth(
        self,
        predicted_mask: np.ndarray,
        ground_truth_mask: np.ndarray
    ) -> Dict[str, Any]:
        """
        Calculates pixel-level precision, recall, specificity, and F1-score
        where synthetic or ground-truthed binary reference labels exist.
        """
        y_true = (ground_truth_mask > 0).astype(int).ravel()
        y_pred = (predicted_mask > 0).astype(int).ravel()

        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        tn, fp, fn, tp = cm.ravel()

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        iou = tp / (tp + fp + fn) if (tp + fp + fn) > 0 else 0.0

        return {
            "true_positives": int(tp),
            "false_positives": int(fp),
            "true_negatives": int(tn),
            "false_negatives": int(fn),
            "precision": round(float(precision), 4),
            "recall": round(float(recall), 4),
            "f1_score": round(float(f1), 4),
            "iou_jaccard": round(float(iou), 4)
        }

    def generate_evaluation_plots(
        self,
        metrics: Dict[str, Any],
        output_filename: str = "model_evaluation.png"
    ) -> str:
        """
        Generates a 4-panel diagnostic plot for the ML risk prediction model:
        1. Confusion Matrix (Baseline vs RF)
        2. Feature Importance Ranking
        3. Precision-Recall Curve
        4. Predicted Risk vs. Observed Subsequent Disturbance Distribution
        """
        fig, axes = plt.subplots(2, 2, figsize=(11, 8.5), facecolor="#fcfdfc")
        
        # 1. Feature Importance Ranking
        ax1 = axes[0, 0]
        feat_imp = metrics.get("feature_importance", {})
        if feat_imp:
            sorted_feats = sorted(feat_imp.items(), key=lambda x: x[1])
            names = [x[0].replace("_", " ").title() for x in sorted_feats]
            vals = [x[1] for x in sorted_feats]
            
            bars = ax1.barh(names, vals, color="#2e7d32", height=0.55)
            ax1.set_title("A. Random Forest Feature Importance", fontsize=11, fontweight="bold", color="#1f2937")
            ax1.set_xlabel("Relative Importance Weight", fontsize=9)
            ax1.grid(axis='x', linestyle='--', alpha=0.5)
            for bar in bars:
                ax1.text(bar.get_width() + 0.01, bar.get_y() + bar.get_height() / 2,
                         f"{bar.get_width():.3f}", va='center', fontsize=8, color="#374151")
        else:
            ax1.text(0.5, 0.5, "No feature importance data", ha='center', va='center')

        # 2. Model Performance Comparison
        ax2 = axes[0, 1]
        rf_m = metrics.get("random_forest", {})
        base_m = metrics.get("baseline_logistic", {})
        
        categories = ["Precision", "Recall", "F1 Score", "ROC-AUC", "PR-AUC"]
        rf_vals = [rf_m.get("precision", 0), rf_m.get("recall", 0), rf_m.get("f1_score", 0), rf_m.get("roc_auc", 0), rf_m.get("pr_auc", 0)]
        base_vals = [base_m.get("precision", 0), base_m.get("recall", 0), base_m.get("f1_score", 0), base_m.get("roc_auc", 0), base_m.get("pr_auc", 0)]
        
        x = np.arange(len(categories))
        width = 0.35
        ax2.bar(x - width/2, base_vals, width, label='Logistic Baseline', color='#94a3b8')
        ax2.bar(x + width/2, rf_vals, width, label='Random Forest', color='#1b5e20')
        ax2.set_title("B. Model Validation Metrics", fontsize=11, fontweight="bold", color="#1f2937")
        ax2.set_xticks(x)
        ax2.set_xticklabels(categories, fontsize=8)
        ax2.set_ylim(0, 1.1)
        ax2.legend(loc='lower right', fontsize=8)
        ax2.grid(axis='y', linestyle='--', alpha=0.5)

        # 3. Precision-Recall Curve
        ax3 = axes[1, 0]
        y_true = metrics.get("test_y_true", [])
        y_probs = metrics.get("test_y_rf_probs", [])
        if len(y_true) > 0 and len(y_probs) > 0:
            precision, recall, _ = precision_recall_curve(y_true, y_probs)
            ax3.plot(recall, precision, color="#1b5e20", lw=2, label=f"RF (PR-AUC = {rf_m.get('pr_auc', 0):.2f})")
            ax3.axhline(y=np.mean(y_true), color="#dc2626", linestyle='--', label=f"No-Skill Baseline ({np.mean(y_true):.2f})")
            ax3.set_title("C. Precision-Recall Curve", fontsize=11, fontweight="bold", color="#1f2937")
            ax3.set_xlabel("Recall", fontsize=9)
            ax3.set_ylabel("Precision", fontsize=9)
            ax3.set_xlim(0, 1.02)
            ax3.set_ylim(0, 1.02)
            ax3.legend(loc='upper right', fontsize=8)
            ax3.grid(True, linestyle='--', alpha=0.5)
        else:
            ax3.text(0.5, 0.5, "Insufficient test samples", ha='center', va='center')

        # 4. Predicted Risk vs Subsequent Observed Loss Validation
        ax4 = axes[1, 1]
        if len(y_true) > 0 and len(y_probs) > 0:
            bins = [0.0, 0.33, 0.66, 1.0]
            bin_labels = ["Low Risk (<0.33)", "Med Risk (0.33-0.66)", "High Risk (>0.66)"]
            bin_indices = np.digitize(y_probs, bins) - 1
            bin_indices = np.clip(bin_indices, 0, 2)
            
            loss_rates = []
            for b in range(3):
                mask = (bin_indices == b)
                if np.sum(mask) > 0:
                    loss_rates.append(np.mean(np.array(y_true)[mask]) * 100.0)
                else:
                    loss_rates.append(0.0)

            bars4 = ax4.bar(bin_labels, loss_rates, color=['#3b82f6', '#f59e0b', '#dc2626'], width=0.55)
            ax4.set_title("D. Predicted Risk vs Subsequent Disturbance Rate", fontsize=11, fontweight="bold", color="#1f2937")
            ax4.set_ylabel("Observed Disturbance Incidence (%)", fontsize=9)
            ax4.set_ylim(0, max(max(loss_rates) * 1.3, 30))
            ax4.grid(axis='y', linestyle='--', alpha=0.5)
            for bar in bars4:
                ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.0,
                         f"{bar.get_height():.1f}%", ha='center', fontsize=9, fontweight='bold', color="#111827")

        plt.tight_layout()
        save_path = os.path.join(self.output_dir, output_filename)
        plt.savefig(save_path, dpi=200, bbox_inches='tight')
        plt.close()
        logger.info("Saved evaluation plot to %s", save_path)
        return save_path

    def generate_evaluation_markdown_report(
        self,
        detection_metrics: Dict[str, Any],
        model_metrics: Dict[str, Any],
        pa_stats: Dict[str, Any]
    ) -> str:
        """Generates comprehensive academic evaluation report in Markdown."""
        rf_m = model_metrics.get("random_forest", {})
        base_m = model_metrics.get("baseline_logistic", {})
        imbalance = model_metrics.get("class_imbalance", {})

        report = f"""# ForestGuard AI - Technical Evaluation & Benchmark Report

**Report:** System Evaluation & Performance Benchmark  
**Study Area:** Melghat Forest Region, Maharashtra, India  
**Target Variable:** Future canopy disturbance in subsequent evaluation period ($T+1$)  

---

## 1. Machine Learning Deforestation Risk Model Benchmark

The deforestation risk prediction model was trained using spatial lag variables to forecast where canopy loss is most probable in the upcoming monitoring cycle.

### Performance Comparison: Baseline vs. Random Forest
| Metric | Logistic Regression (Baseline) | Random Forest Classifier | Relative Gain |
| :--- | :---: | :---: | :---: |
| **Precision** | {base_m.get('precision', 0):.3f} | **{rf_m.get('precision', 0):.3f}** | +{(rf_m.get('precision', 0) - base_m.get('precision', 0))*100:.1f}% |
| **Recall** | {base_m.get('recall', 0):.3f} | **{rf_m.get('recall', 0):.3f}** | +{(rf_m.get('recall', 0) - base_m.get('recall', 0))*100:.1f}% |
| **F1-Score** | {base_m.get('f1_score', 0):.3f} | **{rf_m.get('f1_score', 0):.3f}** | +{(rf_m.get('f1_score', 0) - base_m.get('f1_score', 0))*100:.1f}% |
| **ROC-AUC** | {base_m.get('roc_auc', 0):.3f} | **{rf_m.get('roc_auc', 0):.3f}** | +{(rf_m.get('roc_auc', 0) - base_m.get('roc_auc', 0)):.3f} |
| **PR-AUC** | {base_m.get('pr_auc', 0):.3f} | **{rf_m.get('pr_auc', 0):.3f}** | +{(rf_m.get('pr_auc', 0) - base_m.get('pr_auc', 0)):.3f} |
| **Brier Score (Calibration)** | — | **{rf_m.get('brier_score', 0):.4f}** | Calibrated Probabilities |

### Class Imbalance & Preprocessing
- **Positive Incidents (Disturbance at T+1):** {imbalance.get('positive_samples', 0)} ({imbalance.get('positive_prevalence_pct', 0)}% prevalence)
- **Negative Control Cells (Intact Forest):** {imbalance.get('negative_samples', 0)}
- **Handling Technique:** Balanced cost-sensitive weighting (`class_weight='balanced'`) and stratified train-test splitting to prevent spatial-temporal leakage.

---

## 2. Protected Area Overlap Breakdown
- **Total Candidate Disturbance Area:** {pa_stats.get('total_candidate_area_ha', 0):.2f} ha
- **Within Core Critical Tiger Sanctuary:** {pa_stats.get('inside_pa_area_ha', 0):.2f} ha ({pa_stats.get('inside_pa_count', 0)} patches)
- **Outside Core / Within Eco-Sensitive Buffer:** {pa_stats.get('outside_pa_area_ha', 0):.2f} ha ({pa_stats.get('outside_pa_count', 0)} patches)

---

## 3. Methodological Limitations & Integrity Principles
1. **Academic Decision-Support:** Predictions and priority rankings serve as guidance for forest rangers and patrol dispatchers. They do not trigger automated sanctions.
2. **Indicator Status:** Visual NDVI drop and predicted risk indicate vulnerability, not confirmed illicit logging. Ground verification is mandatory.
3. **Absence of Proof vs Proof of Absence:** Cloud-masked pixels are excluded from calculations and clearly recorded in data freshness tables.
"""
        report_path = os.path.join(self.output_dir, "evaluation_summary.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        logger.info("Saved evaluation markdown report to %s", report_path)
        return report
