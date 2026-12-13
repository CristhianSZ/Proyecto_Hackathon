# Guion para narración propia

Texto orientativo: podés decirlo con tus palabras. Ajustar pausas al video editado; los resultados mencionados deben coincidir con la ejecución mostrada.

**Origen y problema.** «Durante estos seis meses estudiando ingeniería de datos me encontré con una inquietud: los datos están vivos y cambian. Al mismo tiempo, pueden aparecer errores silenciosos que un proceso termina sin advertir. Me pregunté cómo hacerlos visibles y entender cómo afectan las decisiones que tomamos a partir de los datos.»

**Proyecto y acceso.** «Así nació SILENCIO CERO. Este laboratorio usa como ejemplo datos de un scraper de avisos de automóviles. El acceso está protegido con Amazon Cognito. Para cuidar las credenciales, el video corta la escritura de usuario y contraseña.»

**Primer caso.** «Primero vemos la referencia. Ahora simulo una pérdida de registros. El proceso puede terminar, pero el control compara la cobertura con su umbral y retiene el lote. El panel permite observar la cantidad, la mediana y el último lote aprobado.»

**Investigación con IA.** «Podemos solicitar una investigación con Amazon Bedrock. La respuesta utiliza la evidencia de la ejecución y propone hechos, hipótesis y próximos pasos. Las hipótesis no son una causa confirmada: incluso la IA puede equivocarse y hay que contrastarla con los controles.»

**Datos vivos.** «No todo cambio es un error. Este escenario simula una variación presente tanto en la fuente como en el resultado: los datos cambian y podemos revisar la señal antes de sacar conclusiones.»

**Banco y límites.** «El banco prueba los controles con casos simulados, incluyendo cambios válidos y errores que hoy pasan sin señal. En esta versión detecta 25 de 25 errores de la categoría evaluada, no bloquea 12 cambios válidos y deja visibles ocho puntos ciegos, contados aparte. Son resultados de esta batería, no una garantía sobre producción.»

**AWS y cierre.** «La aplicación está desplegada en AWS: Amplify aloja el panel; Cognito gestiona el acceso; API Gateway y Lambda procesan las solicitudes; S3 y DynamoDB almacenan datos y estados; y Bedrock apoya la investigación. En el README están las instrucciones y limitaciones. SILENCIO CERO busca darles voz a los errores silenciosos para que podamos revisarlos antes de confiar en una decisión.»

No asegurar que detecta todos los errores, que toda variación es incorrecta ni que la IA confirma una causa. El video debe permanecer por debajo de cinco minutos.
