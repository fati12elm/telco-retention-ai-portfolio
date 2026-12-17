"""Shared customer input contract for FastAPI and Streamlit imports."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Customer(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    tenure: int=Field(ge=0,le=120, description='Ancienneté en mois.')
    MonthlyCharges: float=Field(ge=0,le=10000, description='Charges mensuelles dans l’unité monétaire du jeu IBM.')
    TotalCharges: float=Field(ge=0,le=1000000, description='Charges cumulées dans la même unité que MonthlyCharges.')
    Contract: Literal['Month-to-month','One year','Two year']
    InternetService: Literal['DSL','Fiber optic','No']
    PaymentMethod: Literal['Electronic check','Mailed check','Bank transfer (automatic)','Credit card (automatic)']
    TechSupport: Literal['Yes','No','No internet service']
    OnlineSecurity: Literal['Yes','No','No internet service']
    PaperlessBilling: Literal['Yes','No']
    SeniorCitizen: Literal[0,1] = Field(description='0 pour non senior, 1 pour senior.')
class BatchCustomer(Customer):
    customerID: str=Field(min_length=1,max_length=128, description='Identifiant pseudonymisé, unique dans le lot.')
