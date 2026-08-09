# Localización óptima de almacén/CD — Métodos COG y Weber

DUOC UC Viña del Mar. Mg. Fernando Velasco ©

## ¿Qué hace esta aplicación?

Ayuda a definir la mejor ubicación para un almacén o centro de distribución (CD), a partir de la ubicación geográfica y la demanda de cada cliente. Calcula dos resultados sobre un mapa interactivo:

- **COG (Centro de Gravedad):** promedio ponderado de las coordenadas de los clientes.
- **Weber:** punto que minimiza la distancia total ponderada a todos los clientes.

## Cómo usarla

Abre la URL de la aplicación en tu navegador (una vez desplegada, ver más abajo). El mapa se centra automáticamente en Chile.

### Pantalla principal

La página se divide en dos zonas:

- **Panel izquierdo:** búsqueda de ciudad, tabla de clientes y botones de acción.
- **Mapa (derecha):** muestra los clientes y, tras calcular, el resultado (COG y Weber).

### Paso 1 — Buscar ciudad (opcional)

Sirve solo para centrar el mapa en la zona de interés; no agrega clientes.

- Escribe la Ciudad y el País y presiona "Buscar".
- Si dejas la Ciudad en blanco, se centra en el País completo.
- Luego, acerca el mapa (zoom) hasta el punto exacto donde está el cliente.

### Paso 2 — Agregar clientes

Haz clic en el punto exacto del mapa donde se ubica un cliente:

- Se abre una ventana pidiendo Nombre y Demanda (ambos son obligatorios).
- "Agregar cliente" valida los datos y lo registra en la tabla y en el mapa.
- "Cancelar" descarta ese punto sin agregar nada.

### Editar o eliminar clientes

En la tabla "Clientes" se puede corregir cualquier dato en el momento:

- Haz clic sobre Nombre, Demanda, Lat o Lon, escribe el nuevo valor y presiona Enter o haz clic fuera.
- El cambio se refleja de inmediato en el mapa.
- El botón "Eliminar" de cada fila borra ese cliente.

### Calcular la ubicación óptima

Con al menos un cliente ingresado, presiona "Calcular ubicación óptima":

- Se muestran las coordenadas de COG y Weber, y la distancia entre ambos puntos.
- En el mapa aparecen dos marcadores permanentes: verde "COG" y rojo "Weber".
- Se genera además una imagen del resultado, descargable con el botón "Descargar imagen".

### Imprimir el resultado

El botón "Imprimir resultado" abre el diálogo de impresión del navegador, incluyendo solo el resultado (texto e imagen).

### Reiniciar

El botón "Reiniciar" borra todos los clientes y el resultado, previa confirmación.

### Notas

- La búsqueda de ciudad/país y la generación de la imagen requieren conexión a internet (usan OpenStreetMap).
- Máximo 30 clientes por cálculo.
- Las coordenadas se muestran en formato decimal (latitud, longitud).
- Los clientes que agregas se guardan en tu navegador (no en el servidor); si usas otro dispositivo o borras el caché, empiezas de cero.

## Despliegue

Instrucciones de instalación y despliegue en la nube (Render.com): ver [`GUIA_DESPLIEGUE.md`](./GUIA_DESPLIEGUE.md).
