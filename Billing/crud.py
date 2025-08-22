from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func # Import func for SQL aggregate functions
from models import Product, Customer, Bill, BillItem
import schemas
from fastapi import HTTPException

def get_product(db: Session, id=None, name=None):
    if id:
        return db.query(Product).filter(Product.id == id).first()
    if name:
        return db.query(Product).filter(Product.name == name).first()

def create_product(db: Session, product: schemas.ProductCreate):
    db_product = Product(**product.dict())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product

def get_customer_by_phone(db: Session, phone: str):
    return db.query(Customer).filter(Customer.phone == phone).first()

def get_customer_by_name(db: Session, name: str):
    return db.query(Customer).filter(Customer.name == name).first()

def create_customer(db: Session, customer: schemas.CustomerCreate):
    db_customer = Customer(**customer.dict())
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)
    return db_customer

def create_bill(db: Session, bill_data: schemas.BillCreate):
    customer = None
    if bill_data.phone:
        customer = get_customer_by_phone(db, bill_data.phone)
    if not customer and bill_data.name:
        customer = get_customer_by_name(db, bill_data.name)

    # If no customer found and either name or phone is missing, raise an error
    if not customer:
        if not bill_data.name or not bill_data.phone:
             raise HTTPException(status_code=400, detail="Cannot create new customer without both name and phone.")
        customer = create_customer(db, schemas.CustomerCreate(name=bill_data.name, phone=bill_data.phone))
    elif customer and bill_data.name and not customer.name: # Update customer name if missing but provided in bill_data
        customer.name = bill_data.name
        db.add(customer)
        db.commit()
        db.refresh(customer)
    elif customer and bill_data.phone and not customer.phone: # Update customer phone if missing but provided in bill_data
        customer.phone = bill_data.phone
        db.add(customer)
        db.commit()
        db.refresh(customer)


    # Create new bill
    bill = Bill(customer_id=customer.id)
    db.add(bill)
    db.commit()
    db.refresh(bill)

    total_amount = 0

    for item in bill_data.items:
        product = get_product(db, id=item.product_id)
        if product:
            amount = product.price * item.quantity
            total_amount += amount
            db_item = BillItem(bill_id=bill.id, product_id=product.id, quantity=item.quantity, amount=amount)
            db.add(db_item)
        else:
            db.rollback() # Rollback the bill creation if a product is invalid
            raise HTTPException(status_code=400, detail=f"Product with ID {item.product_id} not found.")


    db.commit()
    db.refresh(bill)

    # Attach total_amount directly to the bill object for easy access in templates
    bill.total_amount = total_amount

    return bill

def get_all_bills(db: Session):
    # Eager load customer and items to avoid N+1 queries in templates
    bills = db.query(Bill).options(joinedload(Bill.customer), joinedload(Bill.items).joinedload(BillItem.product)).all()
    for bill in bills:
        # Recalculate total_amount to ensure it's accurate,
        # especially if bill was fetched without explicit total_amount field in DB
        bill.total_amount = sum(item.amount for item in bill.items)
    return bills

def get_bill_by_id(db: Session, bill_id: int):
    # Eager load customer and items for the receipt page
    bill = db.query(Bill).options(joinedload(Bill.customer), joinedload(Bill.items).joinedload(BillItem.product)).filter(Bill.id == bill_id).first()
    if bill:
        # Calculate total_amount for the receipt
        bill.total_amount = sum(item.amount for item in bill.items)
    return bill

def get_all_customers(db: Session):
    customers = db.query(Customer).all()
    for customer in customers:
        # Calculate total purchase amount for each customer
        # This query sums the 'amount' from all bill items associated with the customer
        total_amount = db.query(func.sum(BillItem.amount)). \
                       join(Bill, Bill.id == BillItem.bill_id). \
                       filter(Bill.customer_id == customer.id). \
                       scalar()
        
        # Assign 0.0 if no purchases found (sum returns None for no rows)
        customer.total_purchase_amount = total_amount if total_amount is not None else 0.0
    return customers

def get_all_products(db: Session):
    return db.query(Product).all()

def search_products(db: Session, query: str):
    try:
        product_id = int(query)
        return db.query(Product).filter(Product.id == product_id).all()
    except ValueError:
        return db.query(Product).filter(Product.name.ilike(f"%{query}%")).all()