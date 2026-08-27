"""
Boutique en ligne - Gestion de commandes
Application Streamlit + SQLite

Fonctionnalites:
- Catalogue de produits (image, description, prix, quantite)
- Reservation de commande par le client (nom, telephone, adresse, ville)
- Email automatique au vendeur avec le detail de la commande
- Bouton pour envoyer un email de confirmation au client
- Suivi des paiements (paye / partiel / non paye)
"""

import sqlite3
import smtplib
import os
from contextlib import closing
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import streamlit as st

# =========================================================
# Configuration
# =========================================================
DB_PATH = "shop.db"

# --- Email (Gmail) ---
# IMPORTANT: sur Streamlit Cloud, mets ces valeurs dans les "Secrets"
# (voir le guide). En local tu peux utiliser des variables d'environnement.
def get_secret(key, default=""):
    # 1) essaie les secrets Streamlit (hebergement)
    try:
        return st.secrets[key]
    except Exception:
        # 2) essaie les variables d'environnement (local)
        return os.environ.get(key, default)

SENDER_EMAIL = get_secret("SENDER_EMAIL")      # ton adresse gmail
SENDER_PASSWORD = get_secret("SENDER_PASSWORD")  # App Password (16 caracteres)
SHOP_EMAIL = get_secret("SHOP_EMAIL", SENDER_EMAIL)  # email qui recoit les commandes
SHOP_NAME = get_secret("SHOP_NAME", "Ma Boutique")

# =========================================================
# Base de donnees
# =========================================================
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with closing(get_conn()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                image_url TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                city TEXT NOT NULL,
                email TEXT,
                total REAL NOT NULL,
                paid REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'non_paye',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                unit_price REAL NOT NULL,
                quantity INTEGER NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
            )
        """)


def seed_products_if_empty():
    """Ajoute quelques produits d'exemple si la table est vide."""
    with closing(get_conn()) as conn, conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"]
        if n == 0:
            demo = [
                ("Produit A", "Description du produit A", 120.0, 10,
                 "https://via.placeholder.com/300x200?text=Produit+A"),
                ("Produit B", "Description du produit B", 250.0, 5,
                 "https://via.placeholder.com/300x200?text=Produit+B"),
            ]
            conn.executemany(
                "INSERT INTO products (name, description, price, stock, image_url) VALUES (?,?,?,?,?)",
                demo,
            )


# =========================================================
# Fonctions produits
# =========================================================
def list_products():
    with closing(get_conn()) as conn:
        return conn.execute("SELECT * FROM products ORDER BY id").fetchall()


def add_product(name, description, price, stock, image_url):
    with closing(get_conn()) as conn, conn:
        conn.execute(
            "INSERT INTO products (name, description, price, stock, image_url) VALUES (?,?,?,?,?)",
            (name, description, price, stock, image_url),
        )


def update_product(pid, name, description, price, stock, image_url):
    with closing(get_conn()) as conn, conn:
        conn.execute(
            "UPDATE products SET name=?, description=?, price=?, stock=?, image_url=? WHERE id=?",
            (name, description, price, stock, image_url, pid),
        )


def delete_product(pid):
    with closing(get_conn()) as conn, conn:
        conn.execute("DELETE FROM products WHERE id=?", (pid,))


# =========================================================
# Fonctions commandes
# =========================================================
def create_order(customer_name, phone, address, city, email, cart):
    """cart = liste de dict: {name, price, qty}"""
    total = sum(item["price"] * item["qty"] for item in cart)
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with closing(get_conn()) as conn, conn:
        cur = conn.execute(
            """INSERT INTO orders (customer_name, phone, address, city, email, total, paid, status, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (customer_name, phone, address, city, email, total, 0, "non_paye", created),
        )
        order_id = cur.lastrowid
        for item in cart:
            conn.execute(
                "INSERT INTO order_items (order_id, product_name, unit_price, quantity) VALUES (?,?,?,?)",
                (order_id, item["name"], item["price"], item["qty"]),
            )
            # decrementer le stock
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE name = ?",
                (item["qty"], item["name"]),
            )
    return order_id, total


def list_orders():
    with closing(get_conn()) as conn:
        return conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()


def get_order_items(order_id):
    with closing(get_conn()) as conn:
        return conn.execute(
            "SELECT * FROM order_items WHERE order_id=?", (order_id,)
        ).fetchall()


def update_payment(order_id, paid):
    """Met a jour le montant paye et recalcule le statut."""
    with closing(get_conn()) as conn, conn:
        order = conn.execute("SELECT total FROM orders WHERE id=?", (order_id,)).fetchone()
        total = order["total"]
        if paid <= 0:
            status = "non_paye"
        elif paid >= total:
            status = "paye"
            paid = total
        else:
            status = "partiel"
        conn.execute(
            "UPDATE orders SET paid=?, status=? WHERE id=?", (paid, status, order_id)
        )


# =========================================================
# Emails
# =========================================================
def send_email(to_email, subject, body):
    """Envoie un email via Gmail SMTP. Retourne (ok, message)."""
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        return False, "Email non configure (SENDER_EMAIL / SENDER_PASSWORD manquants)."
    try:
        msg = MIMEMultipart()
        msg["From"] = f"{SHOP_NAME} <{SENDER_EMAIL}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain", "utf-8"))

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
        return True, "Email envoye."
    except Exception as e:
        return False, f"Erreur email: {e}"


def order_details_text(order, items):
    lines = [f"Commande #{order['id']} - {order['created_at']}", ""]
    lines.append(f"Client : {order['customer_name']}")
    lines.append(f"Telephone : {order['phone']}")
    lines.append(f"Ville : {order['city']}")
    lines.append(f"Adresse : {order['address']}")
    if order["email"]:
        lines.append(f"Email : {order['email']}")
    lines.append("")
    lines.append("Produits :")
    for it in items:
        sub = it["unit_price"] * it["quantity"]
        lines.append(f"  - {it['product_name']} x{it['quantity']} = {sub:.2f} DH")
    lines.append("")
    lines.append(f"TOTAL : {order['total']:.2f} DH")
    return "\n".join(lines)


# =========================================================
# Interface Streamlit
# =========================================================
st.set_page_config(page_title=SHOP_NAME, page_icon="🛍️", layout="centered")

init_db()
seed_products_if_empty()

# Panier stocke dans la session
if "cart" not in st.session_state:
    st.session_state.cart = {}  # {product_id: qty}

# --- Menu ---
page = st.sidebar.radio("Menu", ["🛍️ Boutique", "🧾 Mes commandes (Admin)", "⚙️ Gerer produits (Admin)"])

# =========================================================
# PAGE 1 : BOUTIQUE (cote client)
# =========================================================
if page == "🛍️ Boutique":
    st.title(f"🛍️ {SHOP_NAME}")
    st.caption("Choisis tes produits, remplis tes infos et valide ta commande.")

    products = list_products()
    if not products:
        st.info("Aucun produit disponible pour le moment.")
    else:
        for p in products:
            with st.container(border=True):
                cols = st.columns([1, 2])
                with cols[0]:
                    if p["image_url"]:
                        st.image(p["image_url"], width="stretch")
                with cols[1]:
                    st.subheader(p["name"])
                    st.write(p["description"] or "")
                    st.write(f"**{p['price']:.2f} DH**")
                    st.caption(f"Stock : {p['stock']}")
                    if p["stock"] > 0:
                        qty = st.number_input(
                            f"Quantite ({p['name']})",
                            min_value=0, max_value=p["stock"], step=1,
                            key=f"qty_{p['id']}",
                        )
                        if st.button("Ajouter au panier", key=f"add_{p['id']}"):
                            if qty > 0:
                                st.session_state.cart[p["id"]] = qty
                                st.success(f"{qty} x {p['name']} ajoute au panier.")
                            else:
                                st.warning("Choisis une quantite superieure a 0.")
                    else:
                        st.error("Rupture de stock.")

    # --- Panier + formulaire de commande ---
    st.divider()
    st.header("🛒 Mon panier")

    if not st.session_state.cart:
        st.info("Ton panier est vide.")
    else:
        cart_detail = []
        total = 0.0
        prod_by_id = {p["id"]: p for p in list_products()}
        for pid, qty in st.session_state.cart.items():
            p = prod_by_id.get(pid)
            if not p:
                continue
            sub = p["price"] * qty
            total += sub
            cart_detail.append({"name": p["name"], "price": p["price"], "qty": qty})
            st.write(f"- {p['name']} x{qty} = **{sub:.2f} DH**")
        st.write(f"### Total : {total:.2f} DH")

        if st.button("Vider le panier"):
            st.session_state.cart = {}
            st.rerun()

        st.subheader("📝 Mes informations")
        with st.form("order_form"):
            name = st.text_input("Nom complet *")
            phone = st.text_input("Telephone *")
            city = st.text_input("Ville *")
            address = st.text_area("Adresse *")
            email = st.text_input("Email (optionnel, pour recevoir la confirmation)")
            submit = st.form_submit_button("✅ Valider ma commande")

            if submit:
                if not (name and phone and city and address):
                    st.error("Merci de remplir tous les champs obligatoires (*).")
                else:
                    order_id, total = create_order(
                        name, phone, address, city, email, cart_detail
                    )
                    st.success(f"✅ Commande #{order_id} enregistree ! Total : {total:.2f} DH")

                    # Email au vendeur
                    order = [o for o in list_orders() if o["id"] == order_id][0]
                    items = get_order_items(order_id)
                    body = order_details_text(order, items)
                    ok, msg = send_email(
                        SHOP_EMAIL,
                        f"Nouvelle commande #{order_id} - {name}",
                        body,
                    )
                    if ok:
                        st.info("📧 Le vendeur a ete notifie par email.")
                    else:
                        st.warning(f"Commande enregistree mais email non envoye : {msg}")

                    st.session_state.cart = {}

# =========================================================
# PAGE 2 : COMMANDES (cote admin)
# =========================================================
elif page == "🧾 Mes commandes (Admin)":
    st.title("🧾 Gestion des commandes")

    orders = list_orders()
    if not orders:
        st.info("Aucune commande pour le moment.")
    else:
        # Resume paiements
        payes = [o for o in orders if o["status"] == "paye"]
        partiels = [o for o in orders if o["status"] == "partiel"]
        non_payes = [o for o in orders if o["status"] == "non_paye"]

        c1, c2, c3 = st.columns(3)
        c1.metric("✅ Payes", len(payes))
        c2.metric("🟠 Partiels", len(partiels))
        c3.metric("🔴 Non payes", len(non_payes))

        st.divider()

        filtre = st.selectbox(
            "Filtrer par statut",
            ["Tous", "Payes", "Partiels", "Non payes"],
        )
        map_status = {"Payes": "paye", "Partiels": "partiel", "Non payes": "non_paye"}
        if filtre != "Tous":
            orders = [o for o in orders if o["status"] == map_status[filtre]]

        for o in orders:
            badge = {"paye": "✅ Paye", "partiel": "🟠 Partiel", "non_paye": "🔴 Non paye"}[o["status"]]
            with st.expander(f"Commande #{o['id']} - {o['customer_name']} - {badge} - {o['total']:.2f} DH"):
                st.write(f"**Telephone :** {o['phone']}")
                st.write(f"**Ville :** {o['city']}")
                st.write(f"**Adresse :** {o['address']}")
                if o["email"]:
                    st.write(f"**Email :** {o['email']}")
                st.write(f"**Date :** {o['created_at']}")

                items = get_order_items(o["id"])
                st.write("**Produits :**")
                for it in items:
                    st.write(f"- {it['product_name']} x{it['quantity']} = {it['unit_price']*it['quantity']:.2f} DH")

                st.write(f"**Total : {o['total']:.2f} DH** | **Paye : {o['paid']:.2f} DH** | **Reste : {o['total']-o['paid']:.2f} DH**")

                # Mise a jour paiement
                new_paid = st.number_input(
                    "Montant paye (DH)",
                    min_value=0.0, value=float(o["paid"]), step=10.0,
                    key=f"paid_{o['id']}",
                )
                if st.button("💾 Mettre a jour le paiement", key=f"upd_{o['id']}"):
                    update_payment(o["id"], new_paid)
                    st.success("Paiement mis a jour.")
                    st.rerun()

                # Email confirmation au client
                if o["email"]:
                    if st.button("📧 Envoyer 'commande prete' au client", key=f"mail_{o['id']}"):
                        body = (
                            f"Bonjour {o['customer_name']},\n\n"
                            f"Votre commande #{o['id']} est prete !\n\n"
                            f"{order_details_text(o, items)}\n\n"
                            f"Merci pour votre confiance.\n{SHOP_NAME}"
                        )
                        ok, msg = send_email(
                            o["email"],
                            f"Votre commande #{o['id']} est prete",
                            body,
                        )
                        if ok:
                            st.success("📧 Email envoye au client.")
                        else:
                            st.error(msg)
                else:
                    st.caption("Pas d'email client pour cette commande.")

# =========================================================
# PAGE 3 : GERER PRODUITS (cote admin)
# =========================================================
elif page == "⚙️ Gerer produits (Admin)":
    st.title("⚙️ Gestion des produits")

    st.subheader("➕ Ajouter un produit")
    with st.form("add_product"):
        name = st.text_input("Nom")
        description = st.text_area("Description")
        price = st.number_input("Prix (DH)", min_value=0.0, step=10.0)
        stock = st.number_input("Quantite en stock", min_value=0, step=1)
        image_url = st.text_input("URL de l'image (lien https vers la photo)")
        if st.form_submit_button("Ajouter"):
            if name and price > 0:
                add_product(name, description, price, stock, image_url)
                st.success(f"Produit '{name}' ajoute.")
                st.rerun()
            else:
                st.error("Nom et prix obligatoires.")

    st.divider()
    st.subheader("📦 Produits existants")
    for p in list_products():
        with st.expander(f"{p['name']} - {p['price']:.2f} DH - stock {p['stock']}"):
            n = st.text_input("Nom", p["name"], key=f"n_{p['id']}")
            d = st.text_area("Description", p["description"] or "", key=f"d_{p['id']}")
            pr = st.number_input("Prix", value=float(p["price"]), step=10.0, key=f"p_{p['id']}")
            s = st.number_input("Stock", value=int(p["stock"]), step=1, key=f"s_{p['id']}")
            img = st.text_input("Image URL", p["image_url"] or "", key=f"i_{p['id']}")
            c1, c2 = st.columns(2)
            if c1.button("💾 Enregistrer", key=f"save_{p['id']}"):
                update_product(p["id"], n, d, pr, s, img)
                st.success("Modifie.")
                st.rerun()
            if c2.button("🗑️ Supprimer", key=f"del_{p['id']}"):
                delete_product(p["id"])
                st.warning("Supprime.")
                st.rerun()
