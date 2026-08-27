# Guide - Boutique en ligne

## 1. Tester en local (sur ton PC)

Dans le terminal de PyCharm :

```
pip install streamlit
streamlit run main.py
```

Le navigateur s'ouvre sur http://localhost:8501

La base de donnees `shop.db` se cree toute seule au premier lancement,
avec 2 produits d'exemple.

---

## 2. Configurer Gmail (pour les emails automatiques)

Gmail refuse ton mot de passe normal. Il faut un **App Password** :

1. Va sur https://myaccount.google.com/security
2. Active la **validation en 2 etapes** (obligatoire).
3. Cherche "App passwords" / "Mots de passe des applications".
4. Cree un mot de passe -> Google te donne **16 caracteres** (ex: abcd efgh ijkl mnop).
5. C'est CE code (sans les espaces) que tu utilises comme SENDER_PASSWORD.

### En local
Dans le terminal PyCharm, avant de lancer :

Windows PowerShell :
```
$env:SENDER_EMAIL="tonadresse@gmail.com"
$env:SENDER_PASSWORD="abcdefghijklmnop"
$env:SHOP_EMAIL="tonadresse@gmail.com"
$env:SHOP_NAME="Ma Boutique"
streamlit run main.py
```

---

## 3. Heberger en ligne GRATUITEMENT (Streamlit Community Cloud)

### Etape 1 : Mettre le code sur GitHub
1. Cree un compte sur https://github.com
2. Cree un nouveau "repository" (ex: `ma-boutique`).
3. Mets dedans ces 3 fichiers : `main.py`, `requirements.txt`, `rapport_paiements.py`

### Etape 2 : Deployer
1. Va sur https://share.streamlit.io
2. Connecte-toi avec GitHub.
3. Clique "New app" -> choisis ton repo -> fichier principal : `main.py`
4. Clique "Deploy".

### Etape 3 : Ajouter tes secrets (email)
Dans les reglages de l'app (Settings -> Secrets), colle :

```
SENDER_EMAIL = "tonadresse@gmail.com"
SENDER_PASSWORD = "abcdefghijklmnop"
SHOP_EMAIL = "tonadresse@gmail.com"
SHOP_NAME = "Ma Boutique"
```

Ton app aura une adresse du type :
`https://ma-boutique.streamlit.app` -> ca marche sur telephone (responsive).

---

## 4. Voir qui a paye / pas paye

Deux facons :

- **Dans l'app** : onglet "Mes commandes (Admin)" -> resume + filtres.
- **Script separe** : dans le terminal :
  ```
  python rapport_paiements.py
  ```
  (fonctionne en local ou tu as le fichier shop.db)

---

## Note importante sur l'hebergement gratuit
Sur Streamlit Cloud gratuit, la base `shop.db` peut etre reinitialisee
quand l'app "dort" (fichier temporaire). Pour un vrai usage commercial,
il vaut mieux une base persistante (ex: Supabase / PostgreSQL gratuit).
Dis-moi si tu veux que je t'aide a passer sur une base persistante.
