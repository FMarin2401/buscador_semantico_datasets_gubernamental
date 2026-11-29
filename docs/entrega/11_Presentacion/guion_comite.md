# Guion de la presentación ante el comité

Presentación remota de 10 minutos (miércoles 2 de diciembre de 2026). Diapositivas: https://claude.ai/artifact/YWHRzrpBsPYY3iKt6sr5yS (se descargan como PDF o PowerPoint desde el menú Compartir). Lenguaje no técnico: el problema, la solución y el beneficio.

**Antes del turno:** conectarse 10 minutos antes, abrir https://buscador.frankmarincas.dev para que el servidor arranque (la primera visita tarda alrededor de un minuto), dejar abiertas una pestaña en Explorar datos y otra en el inicio de sesión del panel, probar compartir pantalla y tener a mano el video de respaldo: `demo_nube_parte1_busqueda.webm` (búsquedas, ficha y consulta ajena, 32 s) y `demo_nube_parte2_reporte_y_panel.webm` (reporte ciudadano y su atención en el panel, 33 s), grabados contra la URL pública con `grabar_demo_parte1.py` y `grabar_demo_parte2.py`. Para el panel se puede usar el usuario de revisión `revisor_ibero` (rol editor; su contraseña no se versiona).

## 1. Encuentra los datos de tu ciudad con tus propias palabras

[0:00–0:30] Buenas tardes. Soy Francisco Marín, estudiante de Ingeniería en Inteligencia Artificial. Les voy a presentar un buscador para los datos abiertos del Municipio de León. La idea cabe en una frase: que cualquier persona encuentre los datos de su ciudad escribiendo como habla, sin saber cómo se llama oficialmente el dato. Todo lo que verán está funcionando en internet, en la dirección de abajo.

## 2. Los datos públicos existen, pero la gente no los encuentra

[0:30–1:45] Los municipios publican datos abiertos: dónde están las clínicas, las rutas de la basura, los reportes de alumbrado. El problema es que los buscadores de esos portales comparan palabras exactas. Una vecina escribe «dónde tiro las llantas viejas de mi carro», pero el conjunto de datos se llama «Centros de Acopio de Neumáticos». Llantas contra neumáticos: el buscador no encuentra nada y la persona concluye que el dato no existe. El dato sí existe; lo que falla es el puente entre cómo habla la gente y cómo nombra las cosas el gobierno.

## 3. Pierden la ciudadanía, los funcionarios y la transparencia

[1:45–2:30] Esto afecta a tres grupos. A la ciudadanía, que se rinde. A los funcionarios, que contestan una y otra vez preguntas cuya respuesta ya está publicada, y que no se enteran cuando un dato tiene un error. Y a la transparencia misma: publicar datos que nadie encuentra es casi como no publicarlos.

## 4. Un portal donde se busca por significado, no por palabras exactas

[2:30–3:30] El objetivo es un portal donde se busca por significado. Qué hace: encuentra el conjunto de datos correcto entre 75 del municipio a partir de una pregunta normal; deja ver y descargar los datos; permite que el ciudadano reporte un error y recibe un folio; y da a los funcionarios un panel para publicar, atender esos reportes y llevar una bitácora de quién hizo qué. Qué no hace: no inventa ni corrige datos, busca en la descripción de cada conjunto y no dentro de cada fila, no es una app que se instala y por ahora funciona solo en español.

## 5. La inteligencia artificial compara significados, no palabras

[3:30–4:30] ¿Cómo lo logra? Usa un modelo de inteligencia artificial que lee textos en español y los convierte en una especie de huella de significado. Dos frases que dicen lo mismo con palabras distintas quedan con huellas parecidas. El sistema compara la huella de tu pregunta con la de cada conjunto de datos y te muestra los más cercanos. Es como un buen bibliotecario: entiende lo que buscas aunque no sepas el título. Y algo importante: si no hay nada relacionado, te lo dice, en lugar de mostrar cualquier cosa. El modelo es de código abierto y corre en el mismo servidor, así que no hay que pagar por cada búsqueda.

## 6. Lo vemos funcionando en internet

[4:30–7:30] Ahora lo vemos en vivo, en la dirección pública. (Abrir buscador.frankmarincas.dev ya cargado desde antes del turno para evitar la espera del primer arranque.)
1. En Explorar datos escribo «¿Dónde tiro las llantas viejas de mi carro?»: el primer resultado es Centros de Acopio de Neumáticos, aunque no escribí neumáticos.
2. Abro la ficha: veo de qué dependencia es, una vista previa de las columnas y los botones para descargar en CSV, JSON, XML o GeoJSON para mapas.
3. Ahora algo que no tiene que ver: «receta de pastel de chocolate». El sistema no inventa: me dice que no encontró datos y me sugiere qué hacer.
4. Regreso a una ficha y reporto un problema, por ejemplo que el dato está desactualizado. Me da un número de folio.
5. Entro al panel como funcionario: en Reportes de Datasets aparece el reporte; lo paso a «En revisión» y luego a «Resuelto». Queda registrado quién lo atendió.
Plan B: si falla la conexión, reproducir el video de la demostración en la nube.

## 7. Encuentra el dato correcto casi siempre, y no inventa

[7:30–8:15] ¿Qué tan bien funciona? Lo medimos con 100 preguntas escritas como las haría un ciudadano, cada una con su respuesta correcta. En 95 de cada 100, el dato correcto aparece entre los cinco primeros resultados; la meta que nos pusimos era 85. Comparamos cuatro modelos y elegimos el que pasaba la meta sin necesitar más servidor. Además, de 30 preguntas que no tienen nada que ver con el municipio, el sistema rechaza 25 en lugar de mostrar resultados sin sentido. Y responde en menos de dos décimas de segundo.

## 8. Qué gana la gente y qué gana el municipio

[8:15–9:00] ¿Qué gana cada quien? Tiempo: la persona encuentra el dato en segundos, desde su celular, sin conocer el nombre oficial. Costo: el modelo es abierto y vive en el mismo servidor, así que no hay un cobro por cada búsqueda; en producción calculamos alrededor de 97 dólares al mes. Calidad: los ciudadanos se vuelven aliados, porque pueden reportar un error y el municipio le da seguimiento. Y menos riesgo: cada funcionario tiene su rol, todo cambio queda en una bitácora y la seguridad se revisó con seis herramientas.

## 9. Probado, revisado y funcionando en la nube

[9:00–9:30] ¿Por qué confiar en él? Se probó desde el navegador con 28 casos, como lo haría una persona, y pasaron todos. Hay 80 pruebas automáticas que se repiten con cada cambio. Se revisaron 28 posibles problemas de seguridad y los de riesgo alto se corrigieron antes de publicar. Y está en internet, en Microsoft Azure, con su base de datos en la nube y respaldos diarios de siete días.

## 10. Que preguntar por un dato público sea tan fácil como preguntarle a una persona

[9:30–10:00] Para cerrar: la meta es que preguntar por un dato público sea tan fácil como preguntarle a una persona. Los siguientes pasos serían conectarlo con el catálogo oficial del municipio, medirlo con preguntas reales de la gente y revisar las descripciones antes de publicar, porque el buscador es tan bueno como la descripción de cada dato. Pueden probarlo ahora mismo en esta dirección. Muchas gracias; con gusto respondo sus preguntas.

## Preguntas probables del comité

| Pregunta | Respuesta corta |
|---|---|
| ¿En qué se diferencia de un buscador normal? | Un buscador normal compara palabras; este compara el significado de la pregunta con el de cada dato, por eso encuentra «neumáticos» cuando escribes «llantas». |
| ¿Qué pasa si pregunto algo que no existe? | Lo dice: muestra que no encontró datos y sugiere reformular, en lugar de mostrar resultados sin relación (rechaza 25 de 30 preguntas ajenas). |
| ¿Cuánto cuesta operarlo? | El modelo es de código abierto y no cobra por búsqueda. En producción se estima en unos 97 dólares al mes; la demostración actual cuesta unos 6. |
| ¿Quién mantiene los datos? | Cada dependencia; el portal los publica tal como llegan. Los ciudadanos pueden reportar errores y los funcionarios los atienden desde el panel. |
| ¿Es seguro? | Cada funcionario entra con usuario y rol, las contraseñas se guardan cifradas, todo cambio queda en una bitácora y la seguridad se revisó con seis herramientas antes de publicar. |
| ¿Se equivoca? | A veces: en 5 de cada 100 preguntas el dato correcto no queda entre los primeros cinco. Depende mucho de que la descripción de cada dato sea clara. |
| ¿Funciona en el celular? | Sí, en el navegador; está diseñado primero para pantallas pequeñas y tiene control de tamaño de letra. |
