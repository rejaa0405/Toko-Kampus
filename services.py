import sqlite3
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from common import app_for, db, lookup, one, token_user

catalog = app_for("produk")
orders = app_for("pesanan")
payments = app_for("pembayaran")
User = Annotated[str, Depends(token_user)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProductIn(Model):
    nama: str = Field(min_length=1, max_length=100, pattern=r"\S")
    harga: int = Field(ge=1, le=100000000, strict=True)


class Product(ProductIn):
    id: int


class OrderIn(Model):
    produk_id: int = Field(ge=1, strict=True)
    jumlah: int = Field(ge=1, le=1000, strict=True)


class Item(Model):
    produk_id: int
    jumlah: int
    harga_satuan: int


class Note(Model):
    catatan: str = Field(max_length=250)


class Order(Model):
    id: int
    pemilik: str
    total: int
    catatan: str
    item: Item


class PaymentIn(Model):
    pesanan_id: int = Field(ge=1, strict=True)
    metode: Literal["transfer", "tunai"]


class PaymentStatus(Model):
    status: Literal["menunggu", "lunas"]


class Payment(PaymentIn, PaymentStatus):
    id: int
    nominal: int
    pemilik: str


with db("katalog") as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS produk(id INTEGER PRIMARY KEY AUTOINCREMENT,nama TEXT,harga INTEGER)")
with db("pesanan") as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS pesanan(id INTEGER PRIMARY KEY AUTOINCREMENT,pemilik TEXT,total INTEGER,catatan TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS item(pesanan_id INTEGER PRIMARY KEY,produk_id INTEGER,jumlah INTEGER,harga_satuan INTEGER)")
with db("pembayaran") as conn:
    conn.execute("""CREATE TABLE IF NOT EXISTS pembayaran(id INTEGER PRIMARY KEY AUTOINCREMENT,
        pesanan_id INTEGER UNIQUE, metode TEXT,status TEXT,nominal INTEGER,pemilik TEXT)""")


@catalog.get("/produk", response_model=list[Product])
def products():
    with db("katalog") as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM produk ORDER BY id")]


@catalog.post("/produk", status_code=201, response_model=Product)
def add_product(data: ProductIn):
    with db("katalog") as conn:
        key = conn.execute("INSERT INTO produk(nama,harga) VALUES(?,?)", (data.nama, data.harga)).lastrowid
        return {"id": key, **data.model_dump()}


@catalog.get("/produk/{id}", response_model=Product)
def product(id: int):
    with db("katalog") as conn:
        return one(conn, "SELECT * FROM produk WHERE id=?", (id,))


@catalog.put("/produk/{id}", response_model=Product)
def replace_product(id: int, data: ProductIn):
    with db("katalog") as conn:
        if not conn.execute("UPDATE produk SET nama=?,harga=? WHERE id=?", (data.nama, data.harga, id)).rowcount:
            raise HTTPException(404, "Produk tidak ditemukan")
        return {"id": id, **data.model_dump()}


@catalog.delete("/produk/{id}", status_code=204)
def delete_product(id: int):
    with db("katalog") as conn:
        if not conn.execute("DELETE FROM produk WHERE id=?", (id,)).rowcount:
            raise HTTPException(404, "Produk tidak ditemukan")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def order_record(conn, key, user):
    order = one(conn, "SELECT * FROM pesanan WHERE id=? AND pemilik=?", (key, user))
    order["item"] = one(conn, "SELECT produk_id,jumlah,harga_satuan FROM item WHERE pesanan_id=?", (key,))
    return order


@orders.post("/pesanan", status_code=201, response_model=Order)
async def place_order(data: OrderIn, user: User, request: Request):
    product = await lookup(request, "produk", data.produk_id)
    price = product["harga"]
    with db("pesanan") as conn:
        key = conn.execute("INSERT INTO pesanan(pemilik,total,catatan) VALUES(?,?,'')",
                           (user, price * data.jumlah)).lastrowid
        conn.execute("INSERT INTO item VALUES(?,?,?,?)", (key, data.produk_id, data.jumlah, price))
        return order_record(conn, key, user)


@orders.get("/pesanan", response_model=list[Order])
def list_orders(user: User):
    with db("pesanan") as conn:
        return [order_record(conn, r["id"], user) for r in
                conn.execute("SELECT id FROM pesanan WHERE pemilik=? ORDER BY id", (user,))]


@orders.get("/pesanan/{id}", response_model=Order)
def get_order(id: int, user: User):
    with db("pesanan") as conn:
        return order_record(conn, id, user)


@orders.get("/pesanan/{id}/item", response_model=Item)
def get_item(id: int, user: User):
    return get_order(id, user)["item"]


@orders.patch("/pesanan/{id}/catatan", response_model=Order)
def edit_note(id: int, data: Note, user: User):
    with db("pesanan") as conn:
        conn.execute("UPDATE pesanan SET catatan=? WHERE id=? AND pemilik=?", (data.catatan, id, user))
        return order_record(conn, id, user)


@payments.post("/pembayaran", status_code=201, response_model=Payment)
async def make_payment(data: PaymentIn, user: User, request: Request):
    order = await lookup(request, "pesanan", data.pesanan_id)
    with db("pembayaran") as conn:
        try:
            key = conn.execute("""INSERT INTO pembayaran(pesanan_id,metode,status,nominal,pemilik)
                                VALUES(?,?,'menunggu',?,?)""",
                               (data.pesanan_id, data.metode, order["total"], user)).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Pembayaran untuk pesanan ini sudah ada")
        return one(conn, "SELECT * FROM pembayaran WHERE id=?", (key,))


@payments.get("/pembayaran", response_model=list[Payment])
def list_payments(user: User):
    with db("pembayaran") as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM pembayaran WHERE pemilik=? ORDER BY id", (user,))]


@payments.get("/pembayaran/{id}", response_model=Payment)
def get_payment(id: int, user: User):
    with db("pembayaran") as conn:
        return one(conn, "SELECT * FROM pembayaran WHERE id=? AND pemilik=?", (id, user))


@payments.get("/pembayaran/{id}/status", response_model=PaymentStatus)
def get_status(id: int, user: User):
    return {"status": get_payment(id, user)["status"]}


@payments.put("/pembayaran/{id}/status", response_model=Payment)
def change_status(id: int, data: PaymentStatus, user: User):
    with db("pembayaran") as conn:
        conn.execute("UPDATE pembayaran SET status=? WHERE id=? AND pemilik=?", (data.status, id, user))
        return one(conn, "SELECT * FROM pembayaran WHERE id=? AND pemilik=?", (id, user))
