# Guía rápida: subir "Localización COG/Weber" a la nube

Archivos incluidos: `app.py`, `requirements.txt`, `Procfile`, `render.yaml`.

## 1. Probar localmente (opcional)
```
pip install -r requirements.txt
python app.py
```
Abre http://localhost:5000 en tu navegador.

## 2. Subir el código a GitHub
1. Crea un repositorio nuevo en github.com (puede ser privado).
2. En tu carpeta local con estos archivos:
```
git init
git add .
git commit -m "Version web COG/Weber"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/TU_REPO.git
git push -u origin main
```

## 3. Desplegar en Render.com (gratis)
1. Crea cuenta en render.com (puedes usar tu cuenta de GitHub).
2. Click "New +" → "Web Service".
3. Conecta tu repositorio de GitHub.
4. Render detecta el `render.yaml` automáticamente (Build: `pip install -r requirements.txt`, Start: `gunicorn app:app`). Si no lo detecta, complétalo manual.
5. Elige el plan **Free** y click "Create Web Service".
6. En unos minutos tendrás una URL pública (ej. `https://localizacion-cog-weber.onrender.com`) que puedes compartir.

## Notas
- El plan gratis de Render "duerme" el servicio tras 15 min sin uso; el primer acceso tras dormir tarda ~30 seg en despertar. Es normal.
- Los clientes que agregues se guardan en el navegador (localStorage), no en el servidor — cada usuario ve solo su propia lista.
- Si más adelante quieres las otras 3 herramientas en la nube, el proceso se repite igual una vez migradas.
