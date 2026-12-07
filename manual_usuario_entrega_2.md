# Manual de usuario y casos de uso — entrega 2

## 1. Inicio y configuración

Se requiere Python 3.9.10 y los archivos de esta carpeta; no se instalan paquetes adicionales. Abra IDLE con `proyecto_entrega_2` como directorio de trabajo, abra `proyecto_entrega_2.py` y pulse **F5**. En una terminal situada en la carpeta, ejecute `python proyecto_entrega_2.py` (o `python3`, según el equipo).

La carpeta incluye `BaseDeDatosAplicacion.db`, creada como copia de la base de la entrega 1 y actualizada posteriormente durante las pruebas. El programa conserva el mismo nombre y acceso relativo a la base. Abra IDLE o la terminal con `proyecto_entrega_2` como directorio de trabajo para utilizar esa copia. Si ejecuta desde otra carpeta, SQLite buscará allí otra base con el mismo nombre y podría crear una vacía. Si elimina la copia, el programa crea una base vacía con sus tablas; para recuperar los datos, restaure un respaldo de la base que desee recuperar.

Para enviar comprobantes, si todavía no existe `configuracion_correo.json`, copie `configuracion_correo.ejemplo.json` con ese nombre en la carpeta del programa. Revise el servidor `smtp.gmail.com`, puerto 587, usuario y remitente, y escriba en `clave` la contraseña de aplicación de Gmail. Guarde el JSON. El archivo contiene una contraseña legible: manténgalo privado y fuera de la entrega y de Git. No es necesario configurar el archivo en cada inicio. El correo necesita internet y autorización de la cuenta; podría llegar a Spam.

## 2. Navegación y datos

En el menú principal digite `1` para libros, `2` para usuarios o `3` para préstamos. Seleccione el número de la opción y presione Enter. `0` vuelve al menú anterior o sale desde el principal. En confirmaciones también se usa `0` para cancelar. En cualquier campo de captura escriba `/CANCELAR` para abandonar la operación y volver; el programa informará qué no se hizo. Esa palabra está reservada. `0` puede ser un documento o identificador válido, pero no es una fecha válida ni un número de préstamo válido.

Los textos se guardan en mayúsculas, admiten tildes y hasta 120 caracteres imprimibles. La tilde diferencia identificadores; se reconocen sus formas Unicode equivalentes. Documento y teléfono admiten entre 1 y 30 dígitos, incluidos ceros iniciales. Las fechas se escriben con dos dígitos de día y mes: `05/07/2026`, no `5/07/2026`. El correo debe tener formato válido. Ante un error de digitación, el programa explica el formato y vuelve a solicitar el dato.

## 3. Casos de uso

Los casos describen el resultado esperado; las opciones de menú indicadas son las que ve la persona que usa el programa.

### CU01 — Registrar libro
- **Actor:** operador de biblioteca. **Precondición:** estar en Libros; identificador no registrado.
- **Flujo:** elegir `1`; digitar identificador, título, autor, género y fecha de publicación.
- **Resultado:** se guarda el libro como disponible y se confirma el registro.
- **Alternativas:** identificador duplicado impide el registro; fecha inválida se vuelve a pedir; `/CANCELAR` lo abandona.

### CU02 — Actualizar estado de libro
- **Actor:** operador. **Precondición:** libro registrado y no prestado.
- **Flujo:** en Libros elegir `2`, escribir identificador; revisar estado y elegir `1` para cambiar entre disponible y en mantenimiento.
- **Resultado:** se guarda el nuevo estado. `0` cancela.
- **Alternativas:** si no existe se informa; si está prestado, debe registrarse su devolución en Préstamos.

### CU03 — Consultar disponibilidad o datos del libro
- **Actor:** operador. **Precondición:** conocer el identificador.
- **Flujo:** en Libros elegir `3` para disponibilidad o `4` para información completa; digitar identificador.
- **Resultado:** se muestra la información. Si no existe, se informa. La opción `5` muestra hasta 100 libros para ayudar a encontrar identificadores.

### CU04 — Registrar usuario
- **Actor:** operador. **Precondición:** documento no registrado.
- **Flujo:** en Usuarios elegir `1`; digitar documento, nombre, apellido, dirección, teléfono y correo.
- **Resultado:** se guarda el usuario. Un documento duplicado impide guardarlo; el teléfono y el correo se validan antes de guardar.

### CU05 — Actualizar contacto
- **Actor:** operador. **Precondición:** usuario registrado.
- **Flujo:** en Usuarios elegir `2`, digitar documento, revisar los datos actuales, elegir dirección (`1`), teléfono (`2`) o correo (`3`) y escribir el dato nuevo.
- **Resultado:** se actualiza solo el dato elegido. `0` o `/CANCELAR` cancela; se informa si el usuario no existe.

### CU06 — Consultar usuario
- **Actor:** operador. **Precondición:** conocer el documento.
- **Flujo:** en Usuarios elegir `3` y escribir el documento.
- **Resultado:** se muestran los datos registrados o se informa que no existe. La opción `4` muestra hasta 100 usuarios.

### CU07 — Registrar préstamo y enviar comprobante
- **Actor:** operador. **Precondiciones:** usuario y libro registrados; libro disponible; usuario sin préstamos pendientes de devolución.
- **Flujo:** en Préstamos elegir `1`; digitar documento e identificador. El sistema muestra la fecha actual; digitar la fecha pactada en `dd/mm/aaaa`.
- **Resultado:** se registra el préstamo y el libro pasa a prestado. Se genera automáticamente el PDF y se intenta enviar al correo del usuario.
- **Alternativas:** la fecha anterior a la de inicio se rechaza. Se informa si el libro no está disponible o el usuario tiene un préstamo sin devolver, incluso vencido. Si falla el PDF o el correo, el préstamo se conserva y puede reintentarse con la opción `4`. `/CANCELAR` antes de guardar abandona el registro.
- **Ejemplo:** si el sistema muestra inicio `05/07/2026`, se puede pactar devolución `05/07/2026` o `20/07/2026`, no `04/07/2026`.

### CU08 — Registrar devolución
- **Actor:** operador. **Precondición:** préstamo existente sin devolver; conocer su número.
- **Flujo:** en Préstamos elegir `2`, escribir número, revisar información y estado, y confirmar con `1`.
- **Resultado:** el préstamo queda devuelto y el libro disponible. `0` cancela; se informa si ya fue devuelto o no existe. La opción `5` ayuda a encontrar números.

### CU09 — Consultar historial de préstamos
- **Actor:** operador. **Precondición:** usuario registrado.
- **Flujo:** en Préstamos elegir `3`, escribir documento; si hay más registros, digitar `1` para avanzar o `0` para volver.
- **Resultado:** se muestran páginas de hasta 100 hasta recorrer todo el historial, con estado vigente, vencido o devuelto. Un préstamo sin devolver vence al día siguiente de su fecha pactada.

### CU10 — Generar y enviar nuevamente un comprobante
- **Actor:** operador. **Precondición:** préstamo existente; configuración e internet para el envío.
- **Flujo:** en Préstamos elegir `4`, digitar el número.
- **Resultado:** se genera nuevamente el PDF y se intenta enviarlo al correo actual del usuario; el préstamo no cambia. Si falla, se informa y se puede reintentar.

### CU11 — Consultar muestras
- **Actor:** operador. **Flujo:** elegir Libros `5`, Usuarios `4` o Préstamos `5`.
- **Resultado:** se muestran hasta 100 registros de ese módulo; no es el historial completo. En una base vacía se informa que no hay registros.

## 4. Problemas frecuentes

- **No aparecen mis datos:** compruebe el directorio de trabajo y el nombre de la base; ejecutar desde otra carpeta puede crear una base vacía distinta.
- **La fecha no es válida:** digite día y mes con dos cifras y un año de cuatro, por ejemplo `05/07/2026`.
- **No se puede prestar:** revise si el libro está disponible y si el usuario o el libro tienen un préstamo sin devolver.
- **No llega el correo:** revise configuración, contraseña de aplicación, internet, correo del usuario y Spam. El préstamo permanece guardado; use Préstamos `4` para reintentar.
- **Desea abandonar un campo:** escriba `/CANCELAR`; para salir de una confirmación o menú use `0`.
