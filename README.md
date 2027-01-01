# Data Analytics Projects

Write-ups of three analytics projects: customer churn prediction, an e-commerce sales dashboard and hospital readmission analysis.

> This repository documents the approach and reported results. It does not include source code, datasets or dashboard files.

| Project | Question | Main methods | Key tools |
|---|---|---|---|
| [Customer churn](#1-customer-churn-prediction-and-analysis) | Who is likely to leave, and why? | Classification | Python, SQL, scikit-learn, Power BI |
| [E-commerce sales](#2-e-commerce-sales-performance-dashboard) | How is the business performing? | KPIs, cohorts, funnel | SQL, BigQuery, dbt, Airflow, Power BI |
| [Patient readmission](#3-healthcare-patient-readmission-analysis) | Who may be readmitted within 30 days? | XGBoost, SHAP | Python, SQL, XGBoost, SHAP, Power BI |

---

## 1. Customer Churn Prediction and Analysis

### Problem
Keeping a customer usually costs much less than winning a new one. Subscription businesses in telecom, SaaS and banking need to know which customers are likely to leave, what drives them away and which interventions could keep them.

### Data
About 10,000 customer records with 25+ features:

| Category | Examples |
|---|---|
| Demographics | Age, gender, location |
| Subscription | Contract type, plan details |
| Usage | Login frequency, session duration |
| Financial | Monthly charges, total spend |
| Support | Number of tickets raised |
| Target | Churn (yes/no) |

### Pipeline
Database → SQL extraction → cleaning → feature engineering → EDA → modelling → evaluation → dashboard → recommendations

```sql
SELECT customer_id, tenure, monthly_charges, contract_type, support_tickets, churn
FROM customer_data;
```

**Cleaning:** mean imputation for numerical gaps and mode imputation for categorical ones, duplicate removal, and outlier detection with boxplots, the IQR method and z-scores.

### What the analysis showed
Churn was higher among customers who had short tenure, were on month-to-month contracts, raised several support tickets or paid higher monthly charges.

### Engineered features
- **Customer lifetime value:** monthly spend × tenure
- **Average monthly usage:** usage / tenure
- **Support ticket frequency:** tickets / tenure

### Modelling
Logistic regression (interpretable, fast), Random Forest and XGBoost (captures complex relationships) were tested. **Random Forest** was selected because it handles non-linear patterns and reports feature importance.

| Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| 88% | 82% | 85% | 83% | 0.91 |

Recall matters here because a missed churner is lost revenue with no chance to intervene.

### Dashboard and recommendations
The Power BI dashboard covers overall churn rate, churn by region and contract type, high-risk customers and revenue at risk.

1. Offer discounts to month-to-month subscribers.
2. Create loyalty programmes for low-tenure customers.
3. Improve support response times.
4. Contact high-risk customers proactively.

**Reported impact:** 70% less effort on churn prediction and an estimated 5–10% potential annual revenue saving.

---

## 2. E-Commerce Sales Performance Dashboard

### Problem
Reporting was scattered, sales trends were hard to see, top products were hard to identify and customer behaviour was poorly understood.

### Data
| Source | Contents |
|---|---|
| Orders | Order ID, customer ID, order date, revenue |
| Customers | Demographics, acquisition source |
| Products | Category, price |
| Web analytics | Sessions, cart activity, conversions |

### Architecture
Website and database → BigQuery warehouse → ETL (scheduled with Airflow) → data modelling (dbt) → Power BI and Tableau dashboards

```sql
SELECT o.order_id, o.order_date, c.customer_id, p.product_category, o.revenue
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN products p ON o.product_id = p.product_id;
```

**Cleaning:** handled duplicate transactions, missing customer details, cancellations and refunds. Refunded transactions were excluded from revenue.

### KPIs
| KPI | Definition |
|---|---|
| Gross merchandise value | Total sales value |
| Average order value | Revenue / orders |
| Conversion rate | Orders / sessions |
| Cart abandonment rate | Abandoned carts / total carts |
| Customer lifetime value | Average revenue × customer lifespan |

### Analysis
**Cohorts:** customers were grouped by first purchase month to study retention, repeat purchases and long-term value.

**Funnel** (example results, as a share of product viewers):

| Product view | Add to cart | Checkout | Purchase |
|---|---|---|---|
| 100% | 42% | 21% | 14% |

### Dashboard pages
Executive summary, sales trends, product performance, customer analytics and funnel analytics.

### Findings and recommendations
Electronics produced 40% of revenue, weekend sales were 30% higher and mobile traffic converted less well.

1. Optimise mobile checkout.
2. Improve product recommendations.
3. Run remarketing campaigns.
4. Reduce checkout friction.

**Reported impact:** 80% better reporting efficiency, 15 fewer hours of manual reporting per week and clearer visibility of sales performance.

---

## 3. Healthcare Patient Readmission Analysis

### Problem
Readmissions within 30 days raise costs and can signal gaps in care. The goal was to flag high-risk patients before discharge.

### Data
About 100,000 patient records: age, gender, diagnosis, admission type, length of stay, number of procedures, previous admissions and readmission status.

**Privacy:** data anonymisation, removal of personally identifiable information, access controls and regulatory compliance practices.

### Analysis and features
Readmission was more likely with longer stays, several previous admissions and chronic disease.

- **Previous admission count:** admissions in the last 12 months
- **Disease severity score:** based on diagnosis category
- **Risk index:** weighted combination of age, diagnosis and length of stay

### Modelling
Logistic regression served as the baseline, Random Forest improved on it and **XGBoost** performed best.

| Accuracy | Precision | Recall | ROC-AUC |
|---|---|---|---|
| 87% | 81% | 90% | 0.92 |

Recall was prioritised because missing a high-risk patient can have serious consequences.

### Explainability
SHAP values show why a patient was flagged and which factors contributed most, for example diabetes, multiple admissions and a long stay. Clinicians can check the reasoning before acting.

### Dashboard and recommendations
The dashboard covers readmission and occupancy rates, high-risk patients, readmission trends, and breakdowns by department and diagnosis.

1. Follow up by phone after discharge.
2. Run medication adherence programmes.
3. Offer enhanced care plans for chronic patients.
4. Intervene early with high-risk patients.

**Reported impact:** better risk identification, lower readmission-related costs and better resource allocation.
