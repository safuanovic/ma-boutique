"""
Rapport des paiements - script independant
A lancer avec : python rapport_paiements.py

Affiche 3 groupes :
  - Clients qui ont paye la totalite
  - Clients qui ont paye partiellement
  - Clients qui n'ont pas paye
"""

import sqlite3

DB_PATH = "shop.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def afficher_groupe(titre, rows):
    print("=" * 55)
    print(titre)
    print("=" * 55)
    if not rows:
        print("  (aucune commande)")
    else:
        total_du = 0
        total_paye = 0
        for o in rows:
            reste = o["total"] - o["paid"]
            total_du += o["total"]
            total_paye += o["paid"]
            print(f"  #{o['id']:<4} {o['customer_name']:<20} {o['phone']:<15} "
                  f"Total: {o['total']:>8.2f}  Paye: {o['paid']:>8.2f}  Reste: {reste:>8.2f}")
        print("-" * 55)
        print(f"  Sous-total du: {total_du:.2f} DH | encaisse: {total_paye:.2f} DH | "
              f"reste a encaisser: {total_du - total_paye:.2f} DH")
    print()


def main():
    conn = get_conn()
    orders = conn.execute("SELECT * FROM orders ORDER BY id").fetchall()
    conn.close()

    payes = [o for o in orders if o["status"] == "paye"]
    partiels = [o for o in orders if o["status"] == "partiel"]
    non_payes = [o for o in orders if o["status"] == "non_paye"]

    print()
    afficher_groupe("CLIENTS QUI ONT PAYE (totalite)", payes)
    afficher_groupe("CLIENTS QUI ONT PAYE PARTIELLEMENT", partiels)
    afficher_groupe("CLIENTS QUI N'ONT PAS PAYE", non_payes)

    # Resume global
    total_global = sum(o["total"] for o in orders)
    encaisse_global = sum(o["paid"] for o in orders)
    print("=" * 55)
    print("RESUME GLOBAL")
    print("=" * 55)
    print(f"  Nombre de commandes : {len(orders)}")
    print(f"  Chiffre d'affaires  : {total_global:.2f} DH")
    print(f"  Encaisse            : {encaisse_global:.2f} DH")
    print(f"  Reste a encaisser   : {total_global - encaisse_global:.2f} DH")
    print()


if __name__ == "__main__":
    main()
