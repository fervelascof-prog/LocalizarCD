"""
Localizacion optima de almacen/CD - Centro de Gravedad (COG) y Metodo Weber

Version web (Flask) para desplegar en la nube. Misma interfaz Leaflet que la
version de escritorio original, pero el "puente" pywebview.api se reemplaza
por llamadas HTTP a este servidor Flask. El listado de clientes vive en el
navegador (localStorage) en vez del servidor, asi cada usuario tiene su propia
sesion sin necesidad de manejar estado por usuario en el backend.

Metodologia:
- Centro de Gravedad (COG): formula cerrada, promedio ponderado de coordenadas.
- Weber: minimiza la distancia euclidiana ponderada (sin elevar al cuadrado)
  usando scipy.optimize.minimize (Nelder-Mead), partiendo del punto COG.

Uso local: python app.py  (o: flask run)
"""

import base64
import io
import json

import numpy as np
import requests
from flask import Flask, jsonify, render_template_string, request
from scipy.optimize import minimize
from staticmap import CircleMarker, StaticMap

app = Flask(__name__)

TITULO_VENTANA = "Localización óptima de almacén/CD - COG y Weber"
PIE = "DUOC UC Viña del Mar. Mg. Fernando Velasco ©"

PAISES_AMERICA = [
    "Argentina", "Bahamas", "Barbados", "Belice", "Bolivia", "Brasil",
    "Canadá", "Chile", "Colombia", "Costa Rica", "Cuba", "Ecuador",
    "El Salvador", "Estados Unidos", "Guatemala", "Guyana", "Haití",
    "Honduras", "Jamaica", "México", "Nicaragua", "Panamá", "Paraguay",
    "Perú", "República Dominicana", "Surinam", "Trinidad y Tobago",
    "Uruguay", "Venezuela",
]

MAX_CLIENTES = 30


# ---------- Geocodificacion ----------

def geocodificar_ciudad(ciudad, pais):
    consulta = f"{ciudad}, {pais}" if ciudad else pais
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": consulta, "format": "json", "limit": 1}
    headers = {"User-Agent": "LocalizacionCOGWeber/1.0"}
    resp = requests.get(url, params=params, headers=headers, timeout=10)
    resp.raise_for_status()
    datos = resp.json()
    if not datos:
        raise ValueError(f"No se encontró '{consulta}'.")
    return float(datos[0]["lat"]), float(datos[0]["lon"])


# ---------- Calculo (COG y Weber) ----------

def centro_de_gravedad(pesos, lats, lons):
    lat_cog = np.sum(pesos * lats) / np.sum(pesos)
    lon_cog = np.sum(pesos * lons) / np.sum(pesos)
    return lat_cog, lon_cog


def metodo_weber(pesos, lats, lons, punto_inicial):
    def costo(coords):
        x, y = coords
        d = np.sqrt((lats - x) ** 2 + (lons - y) ** 2)
        return np.sum(pesos * d)

    res = minimize(costo, x0=punto_inicial, method="Nelder-Mead")
    return res.x[0], res.x[1], res


def distancia(a_lat, a_lon, b_lat, b_lon):
    return float(np.sqrt((a_lat - b_lat) ** 2 + (a_lon - b_lon) ** 2))


def generar_imagen_resultado_base64(pesos, lats, lons, lat_cog, lon_cog, lat_weber, lon_weber):
    m = StaticMap(900, 700, padding_x=50, padding_y=50)
    peso_max = float(pesos.max())

    for peso, lat, lon in zip(pesos, lats, lons):
        radio = 6 + int(14 * (peso / peso_max))
        m.add_marker(CircleMarker((lon, lat), "#1f77b4", radio))

    m.add_marker(CircleMarker((lon_cog, lat_cog), "#2ca02c", 18))
    m.add_marker(CircleMarker((lon_weber, lat_weber), "#d62728", 18))

    imagen = m.render()

    buf = io.BytesIO()
    imagen.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


# ---------- Rutas API ----------

@app.route("/api/buscar_ciudad", methods=["POST"])
def api_buscar_ciudad():
    data = request.get_json(force=True) or {}
    ciudad = (data.get("ciudad") or "").strip()
    pais = (data.get("pais") or "").strip()
    if not pais:
        return jsonify({"error": "Ingresa al menos el país."})
    objetivo = f"{ciudad}, {pais}" if ciudad else pais
    try:
        lat, lon = geocodificar_ciudad(ciudad, pais)
    except Exception as exc:
        return jsonify({"error": f"No se pudo ubicar '{objetivo}': {exc}"})
    return jsonify({"lat": lat, "lon": lon, "solo_pais": not ciudad})


@app.route("/api/calcular", methods=["POST"])
def api_calcular():
    data = request.get_json(force=True) or {}
    clientes = data.get("clientes") or []

    if len(clientes) < 1:
        return jsonify({"error": "Agrega al menos un cliente haciendo clic en el mapa."})
    if len(clientes) > MAX_CLIENTES:
        clientes = clientes[:MAX_CLIENTES]

    try:
        pesos = np.array([float(c["demanda"]) for c in clientes], dtype=float)
        lats = np.array([float(c["lat"]) for c in clientes], dtype=float)
        lons = np.array([float(c["lon"]) for c in clientes], dtype=float)
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Datos de clientes inválidos."})

    lat_cog, lon_cog = centro_de_gravedad(pesos, lats, lons)
    lat_weber, lon_weber, res_opt = metodo_weber(
        pesos, lats, lons, punto_inicial=(lat_cog, lon_cog)
    )
    dist_metodos = distancia(lat_cog, lon_cog, lat_weber, lon_weber)

    resultado = {
        "cog": {"lat": lat_cog, "lon": lon_cog},
        "weber": {
            "lat": lat_weber,
            "lon": lon_weber,
            "success": bool(res_opt.success),
            "message": str(res_opt.message),
        },
        "distancia": dist_metodos,
    }

    try:
        resultado["imagen_base64"] = generar_imagen_resultado_base64(
            pesos, lats, lons, lat_cog, lon_cog, lat_weber, lon_weber
        )
    except Exception as exc:  # sin internet u otro fallo al descargar tiles
        resultado["imagen_error"] = (
            f"No se pudo generar la imagen del mapa ({exc}). "
            "Revisa la conexión del servidor."
        )

    return jsonify(resultado)


# ---------- Interfaz (Leaflet + HTML/JS) ----------

HTML = r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITULO_VENTANA__</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body { height: 100%; margin: 0; font-family: Segoe UI, Arial, sans-serif; font-size: 13px; }
  #app { display: flex; height: 100vh; }
  #panel { width: 380px; min-width: 380px; padding: 12px; box-sizing: border-box; border-right: 1px solid #ccc; display: flex; flex-direction: column; overflow-y: auto; }
  #mapa { flex: 1; }
  h1 { font-size: 16px; margin: 0 0 8px 0; }
  h1 small { display: block; font-weight: normal; color: #666; font-size: 11px; margin-top: 2px; }
  h2 { font-size: 15px; margin: 0 0 4px 0; flex: none; }
  p.hint { color: #555; margin: 0 0 6px 0; flex: none; font-size: 12px; }
  #tabla-wrap { overflow: auto; margin-bottom: 10px; max-height: 260px; flex: none; border: 1px solid #ddd; }
  table { width: 100%; border-collapse: collapse; }
  th, td { border: 1px solid #ddd; padding: 4px 6px; font-size: 12px; white-space: nowrap; }
  th { background: #f2f2f2; text-align: left; position: sticky; top: 0; z-index: 1; }
  td[contenteditable="true"] { background: #fffdf0; cursor: text; }
  .del-btn { background: #eee; border: 1px solid #ccc; border-radius: 3px; font-size: 11px; padding: 2px 6px; cursor: pointer; }
  button { cursor: pointer; padding: 6px 10px; margin-right: 6px; margin-bottom: 8px; }
  #btn-calcular { background: #2e7d32; color: white; border: none; border-radius: 4px; flex: none; }
  #btn-reiniciar { background: #b71c1c; color: white; border: none; border-radius: 4px; flex: none; }
  #resultado { white-space: pre-wrap; background: #f7f7f7; border: 1px solid #ddd; padding: 8px; border-radius: 4px; flex: none; }
  #resultado.error { color: #b71c1c; }
  #imagen-resultado { max-width: 100%; margin-top: 8px; border: 1px solid #ccc; flex: none; }
  #form-ciudad { background: #f0f7f0; border: 1px solid #c8ddc8; border-radius: 6px; padding: 6px 8px 8px; flex: none; }
  .campo-linea { display: flex; align-items: center; gap: 6px; margin-top: 6px; }
  .campo-linea label { flex: 0 0 40px; font-size: 12px; }
  .campo-linea input { flex: 1; box-sizing: border-box; padding: 4px 6px; }
  #fc-msg.error { color: #b71c1c; }
  #fc-msg.ok { color: #2e7d32; }
  .leaflet-tooltip { font-size: 11px; padding: 1px 5px; }
  .etiqueta-resultado { font-weight: bold; color: white; border: none; }
  .etiqueta-cog { background: #2ca02c; }
  .etiqueta-weber { background: #d62728; }
  .etiqueta-resultado.leaflet-tooltip-bottom::before { display: none; }
  .modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 3000; display: none; align-items: center; justify-content: center; }
  .modal-box { background: white; border-radius: 8px; padding: 18px 20px; width: 300px; box-shadow: 0 4px 20px rgba(0,0,0,0.35); box-sizing: border-box; }
  .modal-box h3 { margin: 0 0 4px 0; font-size: 15px; }
  .modal-box label { display: block; font-size: 12px; margin-top: 8px; }
  .modal-box input { width: 100%; box-sizing: border-box; margin-top: 2px; padding: 5px 6px; }
  #modal-error { color: #b71c1c; font-size: 12px; min-height: 16px; margin-top: 6px; }
  .modal-buttons { margin-top: 10px; display: flex; gap: 8px; align-items: center; justify-content: flex-end; }
  #modal-agregar { background: #2e7d32; color: white; border: none; border-radius: 4px; margin: 0; }
  #modal-terminar { background: #eee; border: 1px solid #ccc; border-radius: 4px; margin: 0; }
  #btn-imprimir { background: #555; color: white; border: none; border-radius: 4px; flex: none; }
  #btn-instrucciones { flex: none; margin-bottom: 10px; }
  .modal-box-ancho { width: 480px; max-width: 90vw; max-height: 85vh; display: flex; flex-direction: column; }
  .instrucciones-texto { overflow-y: auto; font-size: 12.5px; line-height: 1.5; color: #333; }
  .instrucciones-texto p { margin: 8px 0; }
  .instrucciones-texto ul { margin: 4px 0; padding-left: 20px; }
  .modal-box-ancho .modal-buttons input[type="checkbox"] { width: auto; margin: 0; }

  @media print {
    #mapa, #form-ciudad, #tabla-wrap, #tabla-limite-msg, .hint,
    #btn-calcular, #btn-reiniciar, #btn-imprimir,
    h2:not(#resultado-titulo) { display: none !important; }
    #panel { width: 100%; min-width: 0; overflow: visible; border: none; }
    #resultado, #imagen-resultado { display: block !important; }
  }
</style>
</head>
<body>
<div id="app">
  <div id="panel">
    <h1>__TITULO_VENTANA__ <small>__PIE__</small></h1>
    <button id="btn-instrucciones" style="background:#1565c0;color:white;border:none;border-radius:4px;">❓ Instrucciones de uso</button>

    <h2>1. Buscar ciudad (opcional)</h2>
    <div id="form-ciudad">
      <div class="campo-linea">
        <label for="fc-ciudad">Ciudad</label>
        <input type="text" id="fc-ciudad" value="Viña del Mar">
      </div>
      <div class="campo-linea">
        <label for="fc-pais">País</label>
        <input type="text" id="fc-pais" value="Chile" list="fc-pais-lista">
        <datalist id="fc-pais-lista"></datalist>
      </div>
      <button id="fc-buscar" style="background:#1565c0;color:white;border:none;border-radius:4px;margin-top:8px;">Buscar (solo centra el mapa)</button>
      <div id="fc-msg" style="font-size:12px;margin-top:4px;"></div>
    </div>

    <h2 style="margin-top:10px;">2. Agregar cliente</h2>
    <p class="hint">Clic en el mapa = nuevo cliente (max. 30). Edita Nombre/Demanda/Lat/Lon en la tabla.</p>

    <h2 style="margin-top:10px;">Clientes</h2>
    <div id="tabla-wrap">
    <table id="tabla-clientes">
      <thead>
        <tr><th>Nombre</th><th>Demanda</th><th>Lat</th><th>Lon</th><th></th></tr>
      </thead>
      <tbody></tbody>
    </table>
    </div>
    <div id="tabla-limite-msg" style="font-size:12px;color:#b71c1c;display:none;margin-top:-6px;margin-bottom:10px;">Se alcanzó el máximo de 30 clientes.</div>

    <button id="btn-calcular">Calcular ubicación óptima</button>
    <button id="btn-reiniciar">Reiniciar</button>

    <h2 id="resultado-titulo">Resultado</h2>
    <div id="resultado">Aún no se ha calculado.</div>
    <img id="imagen-resultado" style="display:none;" />
    <a id="link-descarga" style="display:none;" download="resultado_mapa.png">Descargar imagen</a>
    <button id="btn-imprimir">Imprimir resultado</button>
  </div>
  <div id="mapa"></div>
</div>

<div id="modal-cliente-overlay" class="modal-overlay">
  <div class="modal-box">
    <h3>Nuevo cliente</h3>
    <div id="modal-coords" style="font-size:11px;color:#555;"></div>
    <label>Nombre <input type="text" id="modal-nombre"></label>
    <label>Demanda (peso) <input type="text" inputmode="decimal" id="modal-demanda" value="1"></label>
    <div id="modal-error"></div>
    <div class="modal-buttons">
      <button id="modal-terminar">Cancelar</button>
      <button id="modal-agregar">Agregar cliente</button>
    </div>
  </div>
</div>

<div id="modal-instrucciones-overlay" class="modal-overlay">
  <div class="modal-box modal-box-ancho">
    <h3>Instrucciones de uso</h3>
    <div class="instrucciones-texto">
      <p>Ayuda a definir la mejor ubicación para un almacén o centro de distribución (CD), a partir de la ubicación geográfica y la demanda de cada cliente:</p>
      <ul>
        <li><b>COG (Centro de Gravedad):</b> promedio ponderado de las coordenadas de los clientes.</li>
        <li><b>Weber:</b> punto que minimiza la distancia total ponderada a todos los clientes.</li>
      </ul>
      <p><b>Paso 1 — Buscar ciudad (opcional).</b> Sirve solo para centrar el mapa; no agrega clientes. Escribe Ciudad y País y presiona "Buscar". Si dejas la Ciudad en blanco, se centra en el País completo. Luego acerca el mapa (zoom) hasta el punto exacto del cliente.</p>
      <p><b>Paso 2 — Agregar clientes.</b> Haz clic en el punto exacto del mapa donde está el cliente: se abre una ventana pidiendo Nombre y Demanda (ambos obligatorios). "Agregar cliente" lo registra en la tabla y el mapa; "Cancelar" descarta el punto.</p>
      <p><b>Editar o eliminar clientes.</b> En la tabla, haz clic sobre Nombre, Demanda, Lat o Lon, escribe el nuevo valor y presiona Enter o haz clic fuera. El botón "Eliminar" de cada fila borra ese cliente.</p>
      <p><b>Calcular la ubicación óptima.</b> Con al menos un cliente ingresado, presiona "Calcular ubicación óptima": se muestran COG y Weber, la distancia entre ambos, dos marcadores en el mapa (verde COG, rojo Weber) y una imagen descargable del resultado.</p>
      <p><b>Imprimir el resultado.</b> El botón "Imprimir resultado" abre el diálogo de impresión del navegador, mostrando solo el resultado.</p>
      <p><b>Reiniciar.</b> Borra todos los clientes y el resultado, previa confirmación.</p>
      <p><b>Notas:</b></p>
      <ul>
        <li>La búsqueda de ciudad/país y la imagen requieren conexión a internet (OpenStreetMap).</li>
        <li>Máximo 30 clientes por cálculo.</li>
        <li>Los clientes se guardan en tu navegador (no en el servidor); si usas otro dispositivo o borras el caché, empiezas de cero.</li>
      </ul>
    </div>
    <div class="modal-buttons">
      <label style="font-size:11px;font-weight:normal;display:flex;align-items:center;gap:4px;margin-right:auto;">
        <input type="checkbox" id="modal-instrucciones-noshow"> No volver a mostrar al iniciar
      </label>
      <button id="modal-instrucciones-cerrar" style="background:#2e7d32;color:white;border:none;border-radius:4px;">Entendido</button>
    </div>
  </div>
</div>

<script>
let map, capaClientes, marcadorCOG, marcadorWeber;
const MAX_CLIENTES = 30;
const STORAGE_KEY = 'cog_weber_clientes';
const STORAGE_KEY_INSTRUCCIONES = 'cog_weber_instrucciones_ocultar';
let clientes = [];

function abrirInstrucciones() {
  document.getElementById('modal-instrucciones-overlay').style.display = 'flex';
}

function cerrarInstrucciones() {
  document.getElementById('modal-instrucciones-overlay').style.display = 'none';
  if (document.getElementById('modal-instrucciones-noshow').checked) {
    localStorage.setItem(STORAGE_KEY_INSTRUCCIONES, '1');
  }
}

function cargarClientesGuardados() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    clientes = raw ? JSON.parse(raw) : [];
  } catch (e) {
    clientes = [];
  }
}

function guardarClientes() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(clientes));
}

function initMap() {
  map = L.map('mapa').setView([-35.6, -71.5], 5);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19
  }).addTo(map);

  capaClientes = L.layerGroup().addTo(map);

  map.on('click', (e) => agregarPorClick(e));
}

function limiteAlcanzado() {
  if (clientes.length >= MAX_CLIENTES) {
    document.getElementById('tabla-limite-msg').style.display = 'block';
    return true;
  }
  document.getElementById('tabla-limite-msg').style.display = 'none';
  return false;
}

let clickPendiente = null;

function agregarPorClick(e) {
  if (limiteAlcanzado()) return;
  clickPendiente = e.latlng;
  const n = clientes.length + 1;
  document.getElementById('modal-nombre').value = `Cliente ${n}`;
  document.getElementById('modal-demanda').value = '1';
  document.getElementById('modal-error').textContent = '';
  document.getElementById('modal-coords').textContent =
    `Lat ${e.latlng.lat.toFixed(5)}, Lon ${e.latlng.lng.toFixed(5)}`;
  document.getElementById('modal-cliente-overlay').style.display = 'flex';
  document.getElementById('modal-nombre').focus();
}

function cerrarModalCliente() {
  document.getElementById('modal-cliente-overlay').style.display = 'none';
  clickPendiente = null;
}

function confirmarAgregarCliente() {
  const nombre = document.getElementById('modal-nombre').value.trim();
  const demandaStr = document.getElementById('modal-demanda').value.trim();
  const demanda = parseFloat(demandaStr);
  const errorDiv = document.getElementById('modal-error');

  if (!nombre) {
    errorDiv.textContent = 'Ingresa un nombre.';
    return;
  }
  if (!demandaStr || isNaN(demanda) || demanda <= 0) {
    errorDiv.textContent = 'Ingresa una demanda numérica mayor a 0.';
    return;
  }
  if (!clickPendiente) {
    cerrarModalCliente();
    return;
  }

  clientes.push({ nombre, demanda, lat: clickPendiente.lat, lon: clickPendiente.lng });
  guardarClientes();
  cerrarModalCliente();
  refrescar();
}

function refrescar() {
  limiteAlcanzado();
  renderTabla();
  renderMarcadoresClientes();
}

function renderTabla() {
  const tbody = document.querySelector('#tabla-clientes tbody');
  tbody.innerHTML = '';
  clientes.forEach((c, idx) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td contenteditable="true" data-campo="nombre" data-idx="${idx}">${c.nombre}</td>
      <td contenteditable="true" data-campo="demanda" data-idx="${idx}">${c.demanda}</td>
      <td contenteditable="true" data-campo="lat" data-idx="${idx}">${c.lat.toFixed(5)}</td>
      <td contenteditable="true" data-campo="lon" data-idx="${idx}">${c.lon.toFixed(5)}</td>
      <td><button class="del-btn" data-idx="${idx}">Eliminar</button></td>
    `;
    tbody.appendChild(tr);
  });

  tbody.querySelectorAll('td[contenteditable="true"]').forEach(td => {
    td.addEventListener('blur', () => {
      const tr = td.closest('tr');
      const idx = parseInt(td.dataset.idx, 10);
      const nombre = tr.querySelector('[data-campo="nombre"]').textContent.trim();
      const demanda = parseFloat(tr.querySelector('[data-campo="demanda"]').textContent);
      const lat = parseFloat(tr.querySelector('[data-campo="lat"]').textContent);
      const lon = parseFloat(tr.querySelector('[data-campo="lon"]').textContent);
      if (nombre) clientes[idx].nombre = nombre;
      if (!isNaN(demanda) && demanda > 0) clientes[idx].demanda = demanda;
      if (!isNaN(lat)) clientes[idx].lat = lat;
      if (!isNaN(lon)) clientes[idx].lon = lon;
      guardarClientes();
      refrescar();
    });
    td.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        td.blur();
      }
    });
  });
  tbody.querySelectorAll('.del-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      clientes.splice(parseInt(btn.dataset.idx, 10), 1);
      guardarClientes();
      refrescar();
    });
  });
}

function renderMarcadoresClientes() {
  capaClientes.clearLayers();
  if (clientes.length === 0) return;
  const pesoMax = Math.max(...clientes.map(c => c.demanda));
  clientes.forEach(c => {
    const radio = 5 + 12 * (c.demanda / pesoMax);
    L.circleMarker([c.lat, c.lon], {
      radius: radio, color: '#1f77b4', fillColor: '#1f77b4', fillOpacity: 0.7
    }).bindTooltip(`${c.nombre} (demanda: ${c.demanda})`, { permanent: true, direction: 'top', offset: [0, -6] }).addTo(capaClientes);
  });
}

function limpiarMarcadoresResultado() {
  if (marcadorCOG) { map.removeLayer(marcadorCOG); marcadorCOG = null; }
  if (marcadorWeber) { map.removeLayer(marcadorWeber); marcadorWeber = null; }
}

function calcular() {
  const div = document.getElementById('resultado');
  const img = document.getElementById('imagen-resultado');
  const link = document.getElementById('link-descarga');
  div.className = '';
  div.textContent = 'Calculando...';

  fetch('/api/calcular', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ clientes })
  }).then(r => r.json()).then(res => {
    if (res.error) {
      div.className = 'error';
      div.textContent = res.error;
      img.style.display = 'none';
      link.style.display = 'none';
      return;
    }

    div.className = '';
    let texto = '';
    texto += `Centro de Gravedad (COG): lat ${res.cog.lat.toFixed(6)}, lon ${res.cog.lon.toFixed(6)}\n`;
    texto += `Método Weber: lat ${res.weber.lat.toFixed(6)}, lon ${res.weber.lon.toFixed(6)}\n`;
    texto += `Convergencia Weber: ${res.weber.success ? 'sí' : 'no'} - ${res.weber.message}\n`;
    texto += `Distancia entre COG y Weber: ${res.distancia.toFixed(6)} (unidades de lat/lon)\n`;
    if (res.imagen_error) {
      texto += `\n${res.imagen_error}`;
    }
    div.textContent = texto;

    limpiarMarcadoresResultado();
    marcadorCOG = L.circleMarker([res.cog.lat, res.cog.lon], {
      radius: 10, color: '#1b5e20', weight: 2, fillColor: '#2ca02c', fillOpacity: 1
    }).bindTooltip('COG', { permanent: true, direction: 'bottom', offset: [0, 6], className: 'etiqueta-resultado etiqueta-cog' }).addTo(map);
    marcadorWeber = L.circleMarker([res.weber.lat, res.weber.lon], {
      radius: 10, color: '#7f0000', weight: 2, fillColor: '#d62728', fillOpacity: 1
    }).bindTooltip('Weber', { permanent: true, direction: 'bottom', offset: [0, 6], className: 'etiqueta-resultado etiqueta-weber' }).addTo(map);

    if (res.imagen_base64) {
      const src = 'data:image/png;base64,' + res.imagen_base64;
      img.src = src;
      img.style.display = 'block';
      link.href = src;
      link.style.display = 'inline-block';
    } else {
      img.style.display = 'none';
      link.style.display = 'none';
    }
  }).catch(() => {
    div.className = 'error';
    div.textContent = 'Error de conexión con el servidor.';
  });
}

function reiniciar() {
  if (!confirm('Esto borrará todos los clientes registrados. ¿Continuar?')) return;
  clientes = [];
  guardarClientes();
  refrescar();
  limpiarMarcadoresResultado();
  document.getElementById('resultado').textContent = 'Aún no se ha calculado.';
  document.getElementById('resultado').className = '';
  document.getElementById('imagen-resultado').style.display = 'none';
  document.getElementById('link-descarga').style.display = 'none';
}

function poblarPaises() {
  const lista = document.getElementById('fc-pais-lista');
  const paises = __PAISES_AMERICA__;
  lista.innerHTML = paises.map(p => `<option value="${p}"></option>`).join('');
}

function buscarCiudad() {
  const ciudad = document.getElementById('fc-ciudad').value.trim();
  const pais = document.getElementById('fc-pais').value.trim();
  const msg = document.getElementById('fc-msg');
  const btn = document.getElementById('fc-buscar');

  msg.className = '';
  msg.textContent = 'Buscando...';
  btn.disabled = true;

  fetch('/api/buscar_ciudad', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ciudad, pais })
  }).then(r => r.json()).then(res => {
    btn.disabled = false;
    if (res.error) {
      msg.className = 'error';
      msg.textContent = res.error;
      return;
    }
    msg.className = 'ok';
    const objetivo = ciudad ? `${ciudad}, ${pais}` : pais;
    msg.textContent = `Mapa centrado en ${objetivo}. Haz zoom y clic en la ubicación exacta del cliente.`;
    map.flyTo([res.lat, res.lon], res.solo_pais ? 5 : 13);
  }).catch(() => {
    btn.disabled = false;
    msg.className = 'error';
    msg.textContent = 'Error de conexión con el servidor.';
  });
}

window.addEventListener('DOMContentLoaded', () => {
  cargarClientesGuardados();
  initMap();
  poblarPaises();
  refrescar();
  document.getElementById('btn-calcular').addEventListener('click', calcular);
  document.getElementById('btn-reiniciar').addEventListener('click', reiniciar);
  document.getElementById('fc-buscar').addEventListener('click', buscarCiudad);
  document.getElementById('modal-agregar').addEventListener('click', confirmarAgregarCliente);
  document.getElementById('modal-terminar').addEventListener('click', cerrarModalCliente);
  document.getElementById('modal-demanda').addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); confirmarAgregarCliente(); }
  });
  document.getElementById('modal-nombre').addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); document.getElementById('modal-demanda').focus(); }
  });
  document.getElementById('btn-imprimir').addEventListener('click', () => window.print());
  document.getElementById('btn-instrucciones').addEventListener('click', abrirInstrucciones);
  document.getElementById('modal-instrucciones-cerrar').addEventListener('click', cerrarInstrucciones);
  if (!localStorage.getItem(STORAGE_KEY_INSTRUCCIONES)) {
    abrirInstrucciones();
  }
});
</script>
</body>
</html>
"""


@app.route("/")
def index():
    html = HTML.replace("__PAISES_AMERICA__", json.dumps(PAISES_AMERICA))
    html = html.replace("__TITULO_VENTANA__", TITULO_VENTANA)
    html = html.replace("__PIE__", PIE)
    return render_template_string(html)


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
