from pydantic import BaseModel, Field
from pydantic.config import ConfigDict
from typing import List, Optional

class ProductBase(BaseModel):
    name: str
    price: float

class ProductCreate(ProductBase):
    pass

class Product(ProductBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

class CustomerBase(BaseModel):
    name: str
    phone: str

class CustomerCreate(CustomerBase):
    pass

class Customer(CustomerBase):
    id: int
    total_purchase_amount: float = Field(default=0.0) # <--- ADDED THIS LINE
    model_config = ConfigDict(from_attributes=True)

class BillItemCreate(BaseModel):
    product_id: int
    quantity: int

class BillCreate(BaseModel):
    phone: Optional[str] = None
    name: Optional[str] = None
    items: List[BillItemCreate]

class BillItem(BaseModel):
    product: Product
    quantity: int
    amount: float
    model_config = ConfigDict(from_attributes=True)

class Bill(BaseModel):
    id: int
    customer: Customer
    items: List[BillItem]
    total_amount: Optional[float] = None # Optional because it's calculated

    model_config = ConfigDict(from_attributes=True)