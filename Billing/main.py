from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy.orm import Session
from database import SessionLocal, engine, Base
import crud
import schemas
from typing import List, Optional
from datetime import datetime # Import datetime

Base.metadata.create_all(bind=engine)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse)
def read_index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/show-products/", response_class=HTMLResponse)
def show_products(request: Request, db: Session = Depends(get_db)):
    products = crud.get_all_products(db)
    return templates.TemplateResponse("products.html", {"request": request, "products": products})

@app.get("/add-product/", response_class=HTMLResponse)
def add_product_form(request: Request):
    """
    Displays the form for adding a new product.
    """
    return templates.TemplateResponse("add_product.html", {"request": request})

@app.post("/add-product/", response_class=HTMLResponse)
async def add_product_submit(
    request: Request,
    name: str = Form(...),
    price: float = Form(...),
    db: Session = Depends(get_db)
):
    """
    Handles the submission of the add product form.
    Creates a new product and redirects to the products list.
    """
    try:
        product_create = schemas.ProductCreate(name=name, price=price)
        
        crud.create_product(db=db, product=product_create)
        
        return RedirectResponse(url="/show-products/", status_code=303)
    except ValidationError as e:
        return templates.TemplateResponse(
            "add_product.html",
            {
                "request": request,
                "message": f"Validation Error: {e.errors()}",
                "old_name": name,
                "old_price": price
            },
            status_code=400
        )
    except Exception as e:
        return templates.TemplateResponse(
            "add_product.html",
            {
                "request": request,
                "message": f"An unexpected error occurred: {e}",
                "old_name": name,
                "old_price": price
            },
            status_code=500
        )

@app.get("/show-customers/", response_class=HTMLResponse)
def show_customers(request: Request, db: Session = Depends(get_db)):
    customers = crud.get_all_customers(db)
    return templates.TemplateResponse("customers.html", {"request": request, "customers": customers})

@app.get("/show-bills/", response_class=HTMLResponse)
def show_bills(request: Request, db: Session = Depends(get_db)):
    bills = crud.get_all_bills(db)
    return templates.TemplateResponse("bills.html", {"request": request, "bills": bills})

@app.get("/create-bill/", response_class=HTMLResponse)
def create_bill_form(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse("create_bill.html", {"request": request})

@app.post("/create-bill/", response_class=HTMLResponse)
async def submit_bill_form(
    request: Request,
    customer_name: Optional[str] = Form(None),
    customer_phone: Optional[str] = Form(None),
    product_ids: List[int] = Form([]),
    quantities: List[int] = Form([]),
    db: Session = Depends(get_db)
):
    if not customer_name and not customer_phone:
        return templates.TemplateResponse("create_bill.html", {"request": request, "message": "Either customer name or phone number is required.", "products": crud.get_all_products(db)})

    items_data = []
    if len(product_ids) != len(quantities):
        return templates.TemplateResponse("create_bill.html", {"request": request, "message": "Mismatch in product IDs and quantities.", "products": crud.get_all_products(db)})

    for i in range(len(product_ids)):
        product_id = product_ids[i]
        quantity = quantities[i]
        if quantity > 0:
            items_data.append(schemas.BillItemCreate(product_id=product_id, quantity=quantity))

    if not items_data:
        return templates.TemplateResponse("create_bill.html", {"request": request, "message": "No items selected for the bill.", "products": crud.get_all_products(db)})

    bill_create_data = schemas.BillCreate(
        name=customer_name,
        phone=customer_phone,
        items=items_data
    )

    try:
        new_bill = crud.create_bill(db=db, bill_data=bill_create_data)
        return RedirectResponse(url=f"/bill-receipt/{new_bill.id}", status_code=303)
    except HTTPException as e:
        return templates.TemplateResponse("create_bill.html", {"request": request, "message": e.detail, "products": crud.get_all_products(db)}, status_code=e.status_code)


@app.get("/bill-receipt/{bill_id}", response_class=HTMLResponse)
def get_bill_receipt(request: Request, bill_id: int, db: Session = Depends(get_db)):
    bill = crud.get_bill_by_id(db, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    # Format the current datetime in Python and pass it to the template
    current_datetime_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return templates.TemplateResponse("receipt.html", {"request": request, "bill": bill, "current_datetime": current_datetime_str}) # <--- MODIFIED LINE


@app.get("/search-products/", response_class=JSONResponse)
def search_products(query: str, db: Session = Depends(get_db)):
    products = crud.search_products(db, query)
    return [schemas.Product.from_orm(product).dict() for product in products]