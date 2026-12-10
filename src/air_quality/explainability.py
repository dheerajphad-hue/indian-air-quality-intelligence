"""Post-hoc model interpretation; explanations are not causal evidence."""
from __future__ import annotations
import pandas as pd
from sklearn.inspection import permutation_importance
from .models import fit_candidate_model

def permutation_importance_table(name: str, x_train: pd.DataFrame, y_train: pd.Series,
                                 x_test: pd.DataFrame, y_test: pd.Series,
                                 repeats: int=10) -> pd.DataFrame:
    """Measure test-set MAE increase after feature permutation for interpretation."""
    if name in {"Persistence baseline","Seasonal-naive (24 h)"}:
        return pd.DataFrame(columns=["feature","mae_increase","std"])
    model=fit_candidate_model(name,x_train,y_train)
    result=permutation_importance(model,x_test,y_test,scoring="neg_mean_absolute_error",
                                  n_repeats=repeats,random_state=42,n_jobs=1)
    table=pd.DataFrame({"feature":x_test.columns,"mae_increase":result.importances_mean,
                        "std":result.importances_std})
    return table.sort_values("mae_increase",ascending=False).reset_index(drop=True)

def feature_ablation_sensitivity(name: str, x_train: pd.DataFrame, y_train: pd.Series,
                                 row: pd.DataFrame) -> pd.DataFrame:
    """Compare one prediction with each feature replaced by its training median.

    This is a local perturbation diagnostic, not SHAP and not a causal attribution.
    """
    if name in {"Persistence baseline","Seasonal-naive (24 h)"}:
        return pd.DataFrame(columns=["feature","prediction_change"])
    model=fit_candidate_model(name,x_train,y_train)
    baseline=float(model.predict(row)[0])
    records=[]
    medians=x_train.median(numeric_only=True)
    for column in row.columns:
        changed=row.copy()
        if column in medians:
            changed.loc[:,column]=medians[column]
            altered=float(model.predict(changed)[0])
            records.append({"feature":column,"prediction_change":altered-baseline})
    return pd.DataFrame(records).sort_values("prediction_change",key=abs,ascending=False).reset_index(drop=True)
