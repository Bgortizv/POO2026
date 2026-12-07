# Documentación técnica — entrega 2

## 1. Arquitectura y alcance

`proyecto_entrega_2.py` es el único código fuente de la aplicación. Usa Python 3.9.10 y únicamente la biblioteca estándar; no hay interfaz gráfica ni instalaciones de terceros. El programa mantiene el comportamiento de la entrega anterior y usa el esquema SQLite compatible con ella. Los archivos de `pruebas/` son pruebas, no versiones adicionales de la aplicación.

`main()` crea una conexión y los objetos `ModuloLibros`, `ModuloUsuarios` y `ModuloPrestamos`, construye los diccionarios de menús y cierra la conexión en `finally`. Los módulos son responsables de los flujos, reglas y persistencia. `Libro`, `Usuario` y `Prestamo` representan entidades individuales con atributos privados y presentan sus datos; el estado del préstamo se calcula al consultarlo. La base es la fuente persistente de verdad; los objetos no actualizan automáticamente su copia cuando se modifica la base.

La implementación corresponde al modelo de clases y de datos de `diseno_logico_entrega_2.md`. Los casos de uso de `manual_usuario_entrega_2.md` describen las interacciones desde el punto de vista de la persona usuaria.

### Entidades y módulos: por qué existen dos tipos de clases

En el mundo de la biblioteca hay libros, usuarios y préstamos individuales. Las clases `Libro`, `Usuario` y `Prestamo` representan esas **entidades**. Cada objeto conserva sus datos en atributos individuales, por ejemplo `Usuario` tiene `__documento`, `__nombre`, `__apellido`, `__direccion`, `__telefono` y `__correo`. Un objeto puede construirse con los datos capturados para un nuevo registro o con los datos de una fila existente mediante `desde_fila`.

Las tres entidades heredan de `RegistroBiblioteca`, una clase abstracta que establece el método común `mostrar`. La clase padre no impone que tengan los mismos atributos: exige que cada entidad sepa mostrarse. Cada hija implementa el método usando sus propios campos. Este diseño permite explicar la herencia, el encapsulamiento y la sobrescritura sin ocultar los atributos dentro de un único diccionario.

`ModuloLibros`, `ModuloUsuarios` y `ModuloPrestamos` son clases diferentes que coordinan la captura, las reglas de negocio y la persistencia. Cada objeto de módulo guarda la conexión a la base en `__con`; no representa una entidad individual ni hereda de ella. Para registrar un libro o un usuario, el módulo captura datos validados, crea el objeto correspondiente y usa `datos_para_guardar()` para obtener los parámetros de la inserción. En un préstamo, el módulo valida las condiciones dentro de la transacción, crea un `Prestamo` y guarda sus datos junto con el cambio de estado del libro.

Al consultar un usuario, `ModuloUsuarios.consultar_usuario()` busca su fila en SQLite y la entrega a la función general `mostrar()`. Esta crea un objeto con `Usuario.desde_fila(fila)` y llama a `usuario.mostrar()`. Los objetos son instantáneas: cambiar datos en la base mediante un módulo no actualiza automáticamente un objeto creado antes.

## 2. Encapsulamiento, herencia y polimorfismo

- `RegistroBiblioteca(ABC)` define el contrato abstracto `mostrar(etiquetas=None)`. No se instancia directamente.
- `Libro`, `Usuario` y `Prestamo` heredan el contrato e implementan `mostrar` con datos y formatos propios. La función `mostrar()` despacha a `Libro.mostrar()` o `Usuario.mostrar()` en las consultas; las consultas de préstamos invocan `Prestamo.mostrar()`. La misma operación tiene comportamientos distintos según el tipo del objeto: polimorfismo, como en `ejemplo7.py` y `ejemplo8.py`.
- Cada entidad conserva sus datos en atributos privados individuales, como `__nombre` o `__titulo`; cada módulo conserva la conexión en `__con`. Los accesos se hacen mediante sus métodos públicos. El doble guion aplica *name mangling*, similar al ejemplo 10; no implica seguridad absoluta ni cifrado. Los campos de contacto se modifican mediante `ModuloUsuarios.actualizar_contacto()`, no alterando la copia del objeto.
- `ModuloPrestamos` calcula el estado mediante `Prestamo.estado()`. Las reglas de inserción y devolución se mantienen en métodos transaccionales, no en setters de atributos.

### Cómo se aplica la herencia en este programa

La expresión entre paréntesis indica la clase padre. Las relaciones implementadas son:

| Declaración | Clase padre | Qué aporta la herencia |
| --- | --- | --- |
| `RegistroBiblioteca(ABC)` | `ABC`, de la biblioteca estándar `abc` | Permite declarar el método abstracto `mostrar` mediante `@abstractmethod`; `RegistroBiblioteca` no se puede instanciar mientras ese método sea abstracto. |
| `Libro(RegistroBiblioteca)` | `RegistroBiblioteca` | Hereda el contrato de `mostrar` y lo implementa para imprimir los campos de un libro. |
| `Usuario(RegistroBiblioteca)` | `RegistroBiblioteca` | Hereda el mismo contrato y lo implementa para imprimir los datos de un usuario. |
| `Prestamo(RegistroBiblioteca)` | `RegistroBiblioteca` | Hereda el mismo contrato y lo implementa para mostrar un préstamo. Además define el método propio `estado`. |

El método abstracto de la clase padre no tiene una implementación que muestre datos: contiene `pass`. Cada hija debe proporcionar la suya antes de poder crear objetos de esa clase. Por eso la misma llamada `registro.mostrar()` ejecuta el método correspondiente al tipo real del objeto. Por ejemplo, en la consulta de un libro, `mostrar(fila, etiquetas)` crea un `Libro` y llama a su método `mostrar`; la consulta de un usuario sigue el mismo patrón con `Usuario`. El historial crea objetos `Prestamo` y llama a `mostrar('historial')`.

Los tres tipos son clases hijas hermanas: `Usuario` no hereda de `Libro` y `Prestamo` no hereda de `Usuario`. Cada clase hija define su propio `__init__` y asigna sus atributos individuales. `RegistroBiblioteca` no define atributos de instancia ni requiere un inicializador propio, por lo que estas clases no necesitan llamar a `super().__init__()`. `ModuloLibros`, `ModuloUsuarios` y `ModuloPrestamos` son clases independientes: reciben una conexión y usan los objetos de registro, pero no heredan de `RegistroBiblioteca`.

### Polimorfismo: tipo, datos y puntos de uso

El polimorfismo implementado es **polimorfismo de subtipo mediante sobrescritura de métodos**: las tres clases son subtipos de `RegistroBiblioteca` y cada una proporciona su implementación del método abstracto `mostrar`. Python selecciona la implementación según el tipo real del objeto al ejecutar la llamada. Es un despacho dinámico; no es sobrecarga por tipos de parámetros ni implica que un objeto cambie de clase.

| Implementación | Datos utilizados por `mostrar` | Presentación |
| --- | --- | --- |
| `Libro.mostrar(etiquetas)` | `id`, `titulo`, `autor`, `genero`, `fecha_publicacion`, `estado` | Muestra los campos solicitados; transforma la fecha al formato visible. La consulta de disponibilidad pide solo identificador, título y estado. |
| `Usuario.mostrar(etiquetas)` | `documento`, `nombre`, `apellido`, `direccion`, `telefono`, `correo` | Muestra los campos solicitados con sus etiquetas. |
| `Prestamo.mostrar(etiquetas)` | En historial: `numero`, `titulo`, `libro_id`, `fecha_inicio`, `fecha_devolucion` y estado calculado con `devuelto` y `fecha_devolucion`. En muestra: `numero`, `documento`, `libro_id`, `titulo` y estado calculado. | Con `etiquetas='historial'` presenta fechas y título; sin ese valor presenta el resumen de la muestra. |

No se modifican atributos por llamar a `mostrar`: **cambian los campos consultados y el formato presentado**, no los valores almacenados. Cada atributo privado contiene el valor con que se creó el objeto; el estado del préstamo se calcula y no se guarda como atributo adicional. La elección entre historial y muestra dentro de `Prestamo.mostrar` depende del parámetro; es una condición dentro de una misma implementación, no un segundo caso de polimorfismo por sí sola.

Los lugares concretos donde se utiliza son:

1. La función general `mostrar(fila, etiquetas)`, llamada desde `ModuloLibros.consultar_libro` y `ModuloUsuarios.consultar_usuario`, crea un objeto `Libro` o `Usuario` y ejecuta la misma instrucción `registro.mostrar(etiquetas)`. Python selecciona el método de la clase correspondiente.
2. `ModuloPrestamos.consultar_prestamos` construye un objeto `Prestamo` por cada fila y llama a `mostrar('historial')`.
3. `ModuloPrestamos.listar_prestamos` construye un objeto `Prestamo` por cada fila y llama a `mostrar()` para la muestra.

Los dos últimos puntos usan la implementación sobrescrita de `Prestamo`; como allí ya se conoce el tipo concreto, el ejemplo más claro de una misma llamada que despacha a distintos tipos es el primer punto. `estado()` es un método propio de `Prestamo`, no una sobrescritura del contrato de `RegistroBiblioteca`.

## 3. Clases y métodos

### `RegistroBiblioteca`

- `mostrar(etiquetas=None)`: método abstracto que obliga a las subclases a ofrecer una presentación. No implementa persistencia.

### `Libro`, `Usuario` y `Prestamo`

- `Libro.__init__(identificador, titulo, autor, genero, fecha_publicacion, estado='disponible')`: guarda cada campo en su propio atributo privado. `Libro.desde_fila(fila)` reconstruye el objeto a partir de una fila SQLite y `Libro.datos_para_guardar()` devuelve una tupla para su inserción.
- `Usuario.__init__(documento, nombre, apellido, direccion, telefono, correo)`: guarda cada campo en un atributo privado. `Usuario.desde_fila(fila)` reconstruye el objeto y `Usuario.datos_para_guardar()` devuelve los valores para la inserción.
- `Prestamo.__init__(documento, libro_id, fecha_inicio, fecha_devolucion, numero=None, devuelto=0, titulo=None)`: guarda datos individuales. Antes del registro el número es `None`; SQLite lo asigna al insertar. `Prestamo.desde_fila(fila)` reconstruye el préstamo y `Prestamo.datos_para_guardar()` devuelve los cuatro campos necesarios para insertarlo. El título es opcional y se obtiene al consultar con un `JOIN`.
- Los atributos son privados por convención, no están cifrados. `datos_para_guardar()` devuelve una tupla de valores, no acceso de escritura a los atributos. El constructor recibe valores ya validados por las funciones de captura; no sustituye esas validaciones ni la comprobación de las reglas del módulo.
- `Libro.mostrar(etiquetas=None)`: imprime los campos pedidos; convierte la fecha de publicación al formato visible. La consulta de disponibilidad usa solo identificador, título y estado.
- `Usuario.mostrar(etiquetas=None)`: imprime los datos del usuario con sus etiquetas.
- `Prestamo.estado(hoy=None)`: devuelve `devuelto` si la marca está activa; si no, `vencido` cuando la fecha pactada es anterior a `hoy` y `vigente` en los demás casos. Sin parámetro usa la fecha del equipo; `hoy` permite pruebas reproducibles.
- `Prestamo.mostrar(etiquetas=None)`: imprime la muestra; con `historial` imprime la línea de historial con fechas y estado.

### `ModuloLibros`

- `__init__(conexion)`: conserva la conexión compartida en `__con`.
- `registrar_libro()`: captura campos, crea un `Libro`, valida el identificador existente, inserta sus datos y confirma la operación.
- `actualizar_estado()`: busca el libro, presenta el estado y permite alternar disponible/en mantenimiento; rechaza el cambio directo de uno prestado y permite cancelar.
- `consultar_libro(solo_estado=False)`: busca por identificador sin distinguir mayúsculas; crea un `Libro` para mostrar disponibilidad o información completa.
- `listar_libros()`: consulta y muestra como máximo 100 registros para localizar identificadores.

### `ModuloUsuarios`

- `__init__(conexion)`: conserva la conexión compartida en `__con`.
- `registrar_usuario()`: captura datos validados, crea un `Usuario` e inserta sus datos; la clave primaria evita documentos repetidos.
- `actualizar_contacto()`: muestra los valores actuales, permite seleccionar dirección, teléfono o correo, captura el nuevo valor y confirma el cambio.
- `consultar_usuario()`: consulta por documento y muestra los campos con un objeto `Usuario`.
- `listar_usuarios()`: muestra hasta 100 usuarios para localizar documentos.

### `ModuloPrestamos`

- `__init__(conexion)`: conserva la conexión compartida en `__con`.
- `crear_prestamo(documento, libro_id, inicio, devolucion)`: valida fechas, obtiene bloqueo con `BEGIN IMMEDIATE`, verifica usuario, libro, disponibilidad y ausencia de préstamos sin devolver. Crea un `Prestamo`, inserta sus datos y cambia el libro en la misma transacción; devuelve el número asignado. Un error revierte los cambios.
- `datos_prestamo(numero)`: relaciona préstamo, usuario y libro con `JOIN` y devuelve una fila completa o `None`.
- `pdf_comprobante(fila)`: crea el directorio de comprobantes y construye un PDF individual con encabezado, cuerpo y estado; devuelve la ruta. Emplea una página, Helvetica y codificación cp1252; caracteres no representables se sustituyen en el PDF.
- `enviar_comprobante(fila, ruta)`: lee configuración SMTP de variables de entorno si están completas; en otro caso, del JSON local. Construye un correo con PDF adjunto y usa SSL en 465 o STARTTLS en otros puertos, con tiempo de espera de 20 segundos.
- `comprobante(numero)`: consulta los datos, genera el PDF y trata de enviarlo. Captura errores de archivo, configuración y SMTP; no revierte el préstamo confirmado.
- `registrar_prestamo()`: captura documento, libro y devolución, usa fecha actual, valida el orden y llama a `crear_prestamo` y `comprobante`.
- `devolver(numero)`: en una transacción verifica que exista y no esté devuelto, marca el préstamo y deja disponible el libro.
- `registrar_devolucion()`: consulta número y estado, pide confirmación y llama a `devolver`.
- `consultar_prestamos()`: consulta el historial completo del usuario en páginas de 100 con paginación por número; crea objetos `Prestamo` para mostrar cada fila.
- `listar_prestamos()`: muestra los 100 préstamos más recientes para localizar números, con su estado calculado.

## 4. Funciones generales

- `mayusculas(valor)`: normaliza Unicode NFC y convierte a mayúsculas. Se registra como función SQL `UPPER` para comparar letras con tildes de forma consistente.
- `conectar(ruta=BASE_DATOS)`: abre SQLite, configura filas por nombre y llaves foráneas y crea las tres tablas faltantes; devuelve la conexión. La ruta predeterminada se resuelve desde el directorio de trabajo.
- `texto(etiqueta)`: captura texto imprimible no vacío de hasta 120 caracteres, normaliza a mayúsculas y reconoce `/CANCELAR` mediante una señal `InterruptedError` específica.
- `digitos(etiqueta)`: solicita uno a 30 dígitos y devuelve texto para conservar ceros iniciales.
- `fecha(etiqueta)`: valida `dd/mm/aaaa` y calendario; devuelve fecha ISO. `fecha_visible(valor)` convierte ISO a presentación.
- `correo_valido(valor)`: verifica la estructura del correo; `pedir_correo()` repite la captura hasta obtener uno válido.
- `mostrar(fila, etiquetas)`: informa si no hay fila; crea un `Libro` o `Usuario` e invoca polimórficamente su `mostrar`.
- `estado_prestamo(fila, hoy=None)`: crea un `Prestamo` y delega el cálculo del estado.
- `numero_prestamo(operacion='consultar')`: valida entero positivo dentro del rango de SQLite.
- `menu(con, titulo, opciones)`: presenta opciones, ejecuta el método asociado y controla cancelaciones, errores de integridad, validación y base de datos. Hace `rollback` ante esas situaciones y muestra el resultado de la cancelación.
- `main()`: crea y conecta módulos, construye y presenta menús y cierra la conexión incluso ante interrupción. El bloque `if __name__ == '__main__'` ejecuta `main` solo al iniciar el archivo directamente.

## 5. Datos, variables y transacciones

Constantes: `CARPETA` apunta a la ubicación del código; `BASE_DATOS` es el nombre relativo de la base; `COMPROBANTES` y `CONFIGURACION_CORREO` son rutas junto al archivo Python; `ETIQUETAS_LIBRO` y `ETIQUETAS_USUARIO` relacionan campos y nombres visibles. Los módulos comparten la misma conexión y la cierran al salir. La carpeta de entrega incluye una copia de `proyecto_entrega_1/BaseDeDatosAplicacion.db`, creada con la API de respaldo de SQLite para conservar su esquema y datos de prueba. Se mantiene el mismo nombre y acceso relativo; debe ejecutarse desde `proyecto_entrega_2` para que SQLite abra esa copia. Si no se encuentra en el directorio de trabajo, SQLite crea otra base vacía con las tablas requeridas.

Tablas: `libros` (clave `id` y estado), `usuarios` (clave `documento` y contacto), `prestamos` (clave autoincremental `numero`, claves foráneas `documento` y `libro_id`, fechas ISO y marca `devuelto`). `PRAGMA foreign_keys = ON` activa validación relacional por conexión. Se usan parámetros SQL para los datos; no se crean índices adicionales. Las claves primarias tienen los índices internos habituales de SQLite.

`BEGIN IMMEDIATE` adquiere el bloqueo de escritura antes de comprobar la disponibilidad, para que la verificación y la escritura no queden separadas. El contexto `with conexion` confirma o revierte. El archivo PDF y el correo no son parte de la transacción: el préstamo se conserva si falla el envío.

## 6. Bibliotecas y ejecución

`abc` define el contrato abstracto; `os` lee variables de entorno SMTP; `json` lee la configuración; `re` valida formatos; `sqlite3` almacena datos; `smtplib`, `ssl` y `email.message` construyen y envían correo seguro; `unicodedata` normaliza texto; `datetime` maneja fechas; `pathlib` maneja las rutas de comprobantes y configuración; `textwrap` divide las líneas del PDF. Todas son estándar. No hay bibliotecas gráficas ni instalación adicional.

Ejecute `python proyecto_entrega_2.py` desde esta carpeta, o abra el archivo en IDLE con esta carpeta como directorio de trabajo. Configure `configuracion_correo.json` a partir del ejemplo; su clave queda legible y no debe compartirse. Variables de entorno completas tienen prioridad sobre el archivo. El programa crea las tablas si la base no existe en el directorio de trabajo; no convierte un esquema incompatible.

## 7. Pruebas

Desde la raíz del repositorio: `python -m unittest discover -s proyecto_entrega_2/pruebas -v`. Las pruebas usan bases SQLite en memoria o carpetas temporales, nunca la base real. Cubren captura, cancelación, claves, tildes, flujo de préstamos y devoluciones, historial, PDF, SMTP simulado, ejecución por consola y comportamiento de clases. El envío real depende de credenciales, red y servidor y no se realiza en las pruebas automáticas.
