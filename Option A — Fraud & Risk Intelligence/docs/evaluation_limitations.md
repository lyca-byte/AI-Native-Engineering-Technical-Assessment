
# Evaluation Limitations

## 1. Overview

This document describes the limitations and considerations when interpreting the evaluation results of the Rule-Based Risk Scoring and Isolation Forest methods implemented in RiskLens.

The evaluation is intended to compare the behavior of both methods using the available synthetic dataset and reviewed outcomes. It does not establish real-world fraud detection performance.

Both methods are designed to prioritize customers for further investigation. Their outputs must not be interpreted as definitive proof of fraud.

## 2. Evaluation Dataset Limitations

### 2.1 Synthetic Dataset

The evaluation uses a synthetic dataset generated specifically for the RiskLens project.

Although the dataset includes several intentionally designed activity patterns and data imperfections, it cannot fully represent the complexity, diversity, and behavior of real digital wallet users.

Consequently, the evaluation results may differ from results obtained using actual production fraud data.

### 2.2 Limited Reviewed Outcomes

The dataset contains 300 customers and 45 reviewed outcomes:

| Outcome | Customers |
|---|---:|
| Confirmed Fraud | 20 |
| Confirmed Legitimate | 21 |
| Inconclusive | 4 |
| Unreviewed | 255 |
| Total | 300 |

The reviewed outcome coverage is:

- Reviewed customers: 45
- Total customers: 300
- Review coverage: 15%

Only 41 customers with binary outcomes (`confirmed_fraud` and `confirmed_legitimate`) are used for binary evaluation metrics.

The 4 inconclusive records and 255 unreviewed customers are excluded from binary metrics. Unreviewed customers must not automatically be considered legitimate.

The small number of reviewed outcomes limits the reliability and generalizability of the evaluation metrics.

### 2.3 Review Selection and Verification Bias

Reviewed outcomes may not represent a random sample of all customers.

Customers selected for investigation may already have certain characteristics that make them more likely to be reviewed. This can introduce selection or verification bias.

Additionally, the synthetic reviewed outcomes were generated probabilistically based on the dataset's internal customer groups. They do not represent independently verified real-world fraud cases.

Therefore, evaluation results should be interpreted with these limitations in mind.

## 3. Reviewed Outcomes Are Evaluation-Only

Reviewed outcomes are used exclusively for evaluation.

They are not used to:

- Train the Isolation Forest model.
- Calculate Rule-Based risk scores.
- Determine customer features.
- Adjust model parameters.
- Optimize the Rule-Based alert threshold.

This separation helps prevent reviewed outcomes from directly influencing the scoring methods being evaluated.

The evaluation pipeline explicitly records `labels_used_for_training=False`.

## 4. Rule-Based Evaluation Limitations

### 4.1 Risk Score Is Not Fraud Probability

The Rule-Based method produces a score between 0 and 100.

This score represents a risk prioritization value derived from predefined rules and their weights. It is not a calibrated probability of fraud.

A higher score indicates that more or stronger predefined risk indicators have been triggered. It does not prove that a customer committed fraud.

### 4.2 Alert Threshold

The Rule-Based evaluation uses:

`risk_score >= 30`

as the alert condition.

This threshold follows the existing Phase 6 risk category definition, where a score of 30 enters the Medium category.

The threshold was not optimized using reviewed outcomes.

Changing the threshold may change the number of false positives and false negatives. However, threshold optimization using the current small reviewed dataset could lead to overfitting.

### 4.3 Rule Coverage

The Rule-Based method depends on predefined indicators and thresholds.

Customer behavior that does not match the implemented rules may receive a low score even when the reviewed outcome is confirmed fraud.

This limitation is reflected in the false negative analysis.

## 5. Isolation Forest Evaluation Limitations

### 5.1 Anomaly Is Not Fraud

Isolation Forest identifies observations that differ from the patterns learned from the training data.

The model uses:

`predict() == -1`

to identify an observation as an anomaly.

An anomaly indicates statistical deviation from the learned data distribution. It does not automatically indicate fraudulent activity.

Similarly, an observation classified as an inlier is not guaranteed to be legitimate.

### 5.2 Anomaly Score Is Not Fraud Probability

The anomaly score is calculated using:

`anomaly_score = -decision_function(feature_matrix)`

A higher score indicates a more anomalous observation relative to the learned model.

The anomaly score is not a fraud probability and must not be interpreted as a percentage chance of fraud.

### 5.3 Training and Evaluation Cohort

The Isolation Forest model was trained and evaluated using the same customer cohort and the same evaluation timestamp.

Therefore, the current evaluation is an in-sample evaluation.

It does not demonstrate how well the model generalizes to unseen customers, future activity, or a different data distribution.

An independent evaluation dataset or a suitable temporal validation strategy would be needed to assess generalization.

## 6. Evaluation Metrics Limitations

The binary evaluation uses 41 reviewed customers:

- 20 confirmed fraud.
- 21 confirmed legitimate.

The evaluation excludes inconclusive and unreviewed records.

The resulting metrics are exploratory and sensitive to the small sample size.

### 6.1 Observed Metrics

| Metric | Rule-Based | Isolation Forest |
|---|---:|---:|
| True Positive (TP) | 8 | 19 |
| True Negative (TN) | 18 | 8 |
| False Positive (FP) | 3 | 13 |
| False Negative (FN) | 12 | 1 |
| Precision | 0.7273 | 0.5938 |
| Recall | 0.4000 | 0.9500 |
| F1-score | 0.5161 | 0.7308 |
| Accuracy | 0.6341 | 0.6585 |
| Specificity | 0.8571 | 0.3810 |

These values describe the observed results on the available reviewed subset only.

They should not be treated as estimates of production performance.

### 6.2 False Positive Analysis

Among 21 confirmed legitimate customers:

| Result | Rule-Based | Isolation Forest |
|---|---:|---:|
| False Positives | 3 | 13 |
| True Negatives | 18 | 8 |
| False Positive Rate | 14.29% | 61.90% |

Isolation Forest identified more confirmed fraud cases in the reviewed subset, but it also classified more confirmed legitimate customers as anomalies.

The Rule-Based method produced fewer false positives in this evaluation.

### 6.3 False Negative Analysis

Among 20 confirmed fraud customers:

| Result | Rule-Based | Isolation Forest |
|---|---:|---:|
| False Negatives | 12 | 1 |
| True Positives | 8 | 19 |
| False Negative Rate | 60.00% | 5.00% |

The Rule-Based method did not trigger an alert for 12 confirmed fraud customers.

All 12 had a risk score of 0 and no triggered rules in the current evaluation.

Isolation Forest missed one confirmed fraud customer, CUST0194, which was classified as an inlier.

These observations show differences in how both methods identify unusual or suspicious customer behavior. They do not establish that either method will achieve the same results in real-world deployments.

## 7. Method Comparison Limitations

The top-20 comparison between both methods produced:

| Comparison | Result |
|---|---:|
| Rule-Based Top-20 | 20 |
| Isolation Forest Top-20 | 20 |
| Overlapping Customers | 11 |
| Rule-Based Only | 9 |
| Isolation Forest Only | 9 |
| Jaccard Similarity | 0.3793 |

Jaccard similarity measures the overlap between the two selected customer groups.

It does not measure fraud detection accuracy or prove that both methods identify the same fraudulent customers.

The top-20 selection is an analytical ranking cutoff, not a fraud classification threshold.

## 8. Reproducing Evaluation Results

The executable evaluation integration test can be run from the project root with the virtual environment active:

```powershell
python -m pytest tests/test_evaluation_metrics_service.py -v -s
```

The `-s` option displays the integration-test output in the terminal, including the baseline evaluation summary. In the run reported for this project, **15 tests passed in 5.19 seconds**.

The evaluation flow processes 300 customers using Rule-Based and Isolation Forest outputs, compares the methods, joins the evaluation-only reviewed outcomes, and calculates binary classification metrics for the 41 customers with confirmed binary outcomes.

To run the full regression suite:

```powershell
python -m pytest -v
```

The final Phase 12 regression run collected 300 tests: **300 passed, 0 failed, 0 skipped**, with one non-blocking Starlette TestClient/AnyIO deprecation warning, in 37.83 seconds.

### Ranking Comparison API Is Not Classification Metrics

`GET /api/method-comparison` returns a top-N comparison of Rule-Based and Isolation Forest customer rankings. Its overlap and Jaccard similarity describe ranking agreement only.

It does not return the classification metrics in this document. Classification metrics are calculated by the evaluation service and exercised by `tests/test_evaluation_metrics_service.py`.

## 9. Interpretation and Practical Considerations

The observed evaluation results indicate different trade-offs:

- Rule-Based produced fewer false positives and higher precision and specificity.
- Isolation Forest produced higher recall and F1-score and fewer false negatives in the reviewed subset.
- Rule-Based provides explicit rule-based evidence and reasons that can support analyst investigation.
- Isolation Forest identifies statistical deviations that may not be covered by predefined rules.

Neither method should independently determine whether a customer is fraudulent.

The methods are intended to support human investigation and prioritization. Final decisions should remain with authorized analysts who can examine the available evidence and relevant context.

## 10. Overall Limitations

The main limitations of the current evaluation are:

1. The dataset is synthetic and may not represent real-world customer behavior.
2. Only 45 out of 300 customers have reviewed outcomes.
3. Binary evaluation is based on only 41 reviewed customers.
4. Reviewed outcomes may contain selection and verification bias.
5. Synthetic labels were generated probabilistically and are not independently verified real-world outcomes.
6. Isolation Forest was evaluated on the same cohort used for training.
7. The Rule-Based risk score is not a fraud probability.
8. Isolation Forest anomaly scores are not fraud probabilities.
9. Current metrics are exploratory and cannot establish production fraud detection performance.
10. The results do not prove that one method is universally better than the other.

## 11. Conclusion

The evaluation provides an initial comparison of Rule-Based Risk Scoring and Isolation Forest within the RiskLens synthetic environment.

The Rule-Based method offers transparent, predefined risk indicators and produced fewer false positives in the current reviewed subset.

Isolation Forest identified more confirmed fraud cases in the same subset but also produced more false positives.

These findings demonstrate different operational trade-offs rather than definitive superiority.

Further evaluation using a larger, independently reviewed, representative dataset and an appropriate out-of-sample validation strategy would be necessary before making claims about real-world fraud detection performance.

RiskLens should therefore be treated as a fraud investigation prioritization and decision-support prototype, not an autonomous fraud confirmation system.
