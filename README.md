# Data Analytics Projects

Four analytics exercises in Python and SQL: customer churn, e-commerce sales, hospital readmission and cancellation spikes.

> **All four use real public data.**
>
> Built with AI assistance (Claude).

## Run it

```bash
pip install -r requirements.txt
python churn/main.py
python ecommerce/main.py
python readmission/main.py
python cancellations/main.py
```

Each script writes its metrics and charts to an `outputs/` folder beside it. SQLite stands in for a database or warehouse.

---

## 1. Customer churn ([`churn/`](churn))

**Question:** which telecom customers are likely to leave?

**Data:** [UCI Iranian Churn](https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset) (CC BY 4.0), 3,150 rows. 300 identical rows are removed before splitting, leaving 2,850. The dataset has no customer ID, so some of these may be different customers with identical values.

The script extracts the data with SQL, adds seconds-per-call and call-failure-rate features, and compares Logistic Regression, Random Forest and XGBoost by 5-fold cross-validated ROC-AUC.

**Selected model:** Random Forest (XGBoost was almost level). Test set of 570 rows:

| Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| 91% | 65% | 94% | 77% | 0.98 |

About 16% of customers churn. The model catches most of them, and about one in three flagged customers is a false alarm.

## 2. E-commerce sales ([`ecommerce/`](ecommerce))

**Question:** how is the business performing, do customers come back, and where do orders stall?

**Data:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0), 99,441 orders from 2016 to 2018. The files in `ecommerce/data/` keep only the columns used here and are shared under the same licence.

Orders, items, customers and products are joined in SQL. GMV, order value, retention and category shares use delivered orders only; GMV is item price without freight.

| Delivered orders | GMV (BRL) | Average order value | Repeat customers | Month-1 retention | Late deliveries |
|---|---|---|---|---|---|
| 96,478 | 13.2 million | R$137 | 3.0% | 0.5% | 6.8% |

| Order stage | Orders |
|---|---|
| Placed | 99,441 |
| Approved | 99,281 |
| Shipped | 97,644 |
| Delivered | 96,461 |

This is an order-fulfilment funnel. The data has no browsing or cart events, so cart abandonment cannot be measured.

---

## 3. Patient readmission ([`readmission/`](readmission))

**Question:** which diabetic inpatients are at risk of readmission within 30 days?

**Data:** [UCI Diabetes 130-US Hospitals, 1999-2008](https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008) (CC BY 4.0), 101,766 encounters. Stays ending in death or hospice are removed, leaving 99,343. All of a patient's visits stay on the same side of each split, to avoid leakage. Models are chosen on a validation set and scored on a separate test set.

**Selected model:** XGBoost, explained with SHAP. Test set results:

| Accuracy | Precision | Recall | ROC-AUC |
|---|---|---|---|
| 64% | 17% | 59% | 0.66 |

This is a weak predictor. Only 11% of encounters lead to a 30-day readmission, the three models score about the same, and most flagged patients are not readmitted. It is not suitable for clinical decisions.

## 4. Cancellation spikes ([`cancellations/`](cancellations))

**Question:** in which weeks did a country's order cancellations jump, and who drove it?

**Data:** [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (CC BY 4.0), the December 2009 to December 2010 sheet: 525,461 transaction lines from a UK online retailer. The product description column is dropped to save space. Duplicates and non-product lines (postage, fees, adjustments) are removed, leaving 511,880 lines.

SQL counts lines and cancellations per country per week and uses window functions to total each country's earlier weeks. A week is flagged only if it has at least 100 lines, at least 500 earlier lines, a rate 5 points or more above the baseline and a z-score above 3. The [Excel dashboard](cancellations/outputs/cancellation_dashboard.xlsx) repeats the rules with formulas and breaks each spike down by customer.

| Country | Week of | Rate | Earlier baseline | Main driver |
|---|---|---|---|---|
| France | 27 Sep 2010 | 40.3% | 3.8% | One customer: 45 of 48 cancelled lines |
| Netherlands | 22 Nov 2010 | 11.6% | 0.6% | One customer: all 16 lines |
| Germany | 19 Apr 2010 | 12.5% | 6.1% | Spread over 5 customers |

**Limits:** the rate is per product line, so one large cancelled order can cause a spike. Lines on the same invoice are not independent and many weeks are tested, so the z-score is a screening tool, not proof. The data records cancellations, not reasons.

## Not included yet

Live or web dashboards, and production tooling such as a data warehouse or pipeline scheduler.
