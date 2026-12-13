# Guía de uso del panel

## 1. Entrar

1. Abre el panel y pulsa **Entrar con Cognito**. La pantalla de inicio de sesión es de Amazon Cognito y está en inglés.
2. Si no tienes cuenta, pulsa **Create an account**, elige usuario y una contraseña de al menos 12 caracteres. La cuenta queda confirmada al instante; no se pide correo. Sin correo asociado no hay recuperación de contraseña: si la pierdes, crea otra cuenta.
3. Tras entrar vuelves al panel. **Cerrar sesión** está arriba a la derecha. Si la sesión vence, el panel pide entrar de nuevo.

Cada cuenta ve solo sus propias ejecuciones.

## 2. Simular un error

En «Simular un escenario» elige el escenario y el porcentaje de registros afectados y pulsa **Ejecutar experimento**. Cada experimento trabaja sobre una copia de la muestra de 961 avisos; nada de lo que hagas modifica la muestra original.

| Escenario | Qué hace | Qué debería pasar |
| --- | --- | --- |
| Sin alteraciones | Copia fiel | Se aprueba |
| Pérdida de registros | Quita un porcentaje de registros | Se retiene por cobertura |
| Cambio de escala de precios | Divide por 100 el precio de un porcentaje de registros | Se retiene por contradicción con la fuente |
| IDs duplicados, columna renombrada | Alteran identificadores o el esquema | Se retiene |
| Combustible ausente, categoría inesperada | Datos que la política actual no vigila | Pasa sin señal: es un punto ciego |
| Precio incorrecto desde la fuente | Fuente y salida comparten el error | Se aprueba; solo advierte por el cambio de la mediana, porque no hay contradicción que comparar |
| Cambio legítimo de precio | El precio cambia en la fuente y en la salida | Se aprueba: un cambio real no es un error |

## 3. Leer el resultado

- **Registros / Precio mediano / Último publicado**: el lote evaluado frente a la referencia, y el valor del último lote aprobado.
- **Insignia de estado**: *Lote aprobado* o *Lote retenido*. Un lote retenido no reemplaza al último publicado.
- **Gráfico**: mediana del precio por combustible, referencia frente a lote evaluado.
- **Resultado de los controles**: cada hallazgo indica el control, si es bloqueante o solo una señal, el valor observado y el esperado, con ejemplos.
- **Ejecuciones recientes**: las últimas del usuario; pulsa una para verla de nuevo.

Que un lote se apruebe no prueba que los datos estén bien: los controles detectan señales conocidas.

## 4. Investigar con IA

Con un lote que tenga hallazgos pulsa **Investigar con IA**. Tarda unos 15 a 25 segundos; el panel muestra el progreso. El informe tiene tres partes:

- **Hechos**: cifras calculadas por el motor (registros, cambio de la mediana, control incumplido) y el patrón que sugieren.
- **Hipótesis**: causas posibles, siempre no confirmadas.
- **Próximo paso**: comprobaciones concretas y datos que faltan.

Si falla, aparece **Reintentar investigación** (una sola vez). La evidencia sigue disponible aunque la IA no responda. En un lote retenido puedes escribir una **nota de resolución**; el lote sigue retenido.

## 5. Banco de pruebas

Mide qué detectan los controles con 45 casos reproducibles. Pulsa **Ejecutar banco**:

- **Errores detectados** y **Cambios válidos bloqueados**: cuántos errores etiquetados se detectan y cuántos cambios legítimos se bloquean por error.
- **Lo que los controles no ven hoy**: los puntos ciegos, cada uno con el motivo por el que pasa y qué lo cerraría.
- **Ver los casos uno por uno**: tabla con filtros por tipo y las señales que saltaron.
- **Opciones avanzadas**: importar y exportar el catálogo en JSON, y cambiar la cobertura mínima para ver qué casos cambian de resultado (se resaltan en la tabla).

Los resultados son de simulaciones con etiquetas controladas, no de producción.

## 6. Límites

Por usuario y día: 50 experimentos, 20 investigaciones y 20 ejecuciones del banco; además hay topes globales. Al agotarlos el panel muestra el mensaje de la API y se renueva al día siguiente (UTC).

## 7. Problemas frecuentes

| Síntoma | Qué hacer |
| --- | --- |
| «Tu sesión venció» | Pulsa Entrar con Cognito otra vez |
| «Alcanzaste el límite diario…» | Espera al día siguiente |
| La investigación queda en curso más de un minuto | Selecciona de nuevo la ejecución; si falló, usa Reintentar |
| El panel no carga datos | Comprueba la conexión y ejecuta `scripts/check-preview.ps1` |

Para usar la herramienta con tus propios archivos desde la línea de comandos, ver [referencia-api.md](referencia-api.md#línea-de-comandos-sin-nube).
