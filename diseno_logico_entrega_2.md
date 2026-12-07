# Diseño lógico orientado a objetos — entrega 2

## Alcance

Sistema de biblioteca por consola para gestionar libros, usuarios y préstamos. Mantiene las funciones de `Proyecto.docx` y aplica el encapsulamiento, la herencia y el polimorfismo pedidos en `Proyecto2.docx`. Las muestras de hasta 100 registros, la cancelación y el reenvío son funciones adicionales de apoyo. El modelo siguiente describe las clases **efectivamente implementadas**, no clases hipotéticas.

## Modelo de clases

`Libro`, `Usuario` y `Prestamo` representan entidades individuales de la biblioteca; cada objeto contiene los datos individuales de una entidad. Comparten la clase abstracta `RegistroBiblioteca`, que exige el método `mostrar` sin imponer campos idénticos. Los datos particulares de cada entidad se guardan en atributos privados individuales, por ejemplo `__titulo` en `Libro` y `__nombre` en `Usuario`.

Por otra parte, `ModuloLibros`, `ModuloUsuarios` y `ModuloPrestamos` agrupan las operaciones de captura, consulta y actualización de cada módulo usando la conexión a la base. No son entidades individuales ni heredan de ellas; crean objetos de entidad al registrar y consultar información; los módulos aplican las reglas y guardan los datos.

```mermaid
classDiagram
    class RegistroBiblioteca {
        <<abstract>>
        +mostrar(etiquetas)
    }
    class Libro {
        -__identificador: str
        -__titulo: str
        -__autor: str
        -__genero: str
        -__fecha_publicacion: str
        -__estado: str
        +desde_fila(fila)
        +datos_para_guardar()
        +mostrar(etiquetas)
    }
    class Usuario {
        -__documento: str
        -__nombre: str
        -__apellido: str
        -__direccion: str
        -__telefono: str
        -__correo: str
        +desde_fila(fila)
        +datos_para_guardar()
        +mostrar(etiquetas)
    }
    class Prestamo {
        -__documento: str
        -__libro_id: str
        -__fecha_inicio: str
        -__fecha_devolucion: str
        -__numero: int
        -__devuelto: int
        -__titulo: str
        +desde_fila(fila)
        +datos_para_guardar()
        +estado(hoy)
        +mostrar(etiquetas)
    }
    class ModuloLibros {
        -__con: Connection
        +registrar_libro()
        +actualizar_estado()
        +consultar_libro(solo_estado)
        +listar_libros()
    }
    class ModuloUsuarios {
        -__con: Connection
        +registrar_usuario()
        +actualizar_contacto()
        +consultar_usuario()
        +listar_usuarios()
    }
    class ModuloPrestamos {
        -__con: Connection
        +crear_prestamo(documento, libro_id, inicio, devolucion)
        +datos_prestamo(numero)
        +registrar_prestamo()
        +devolver(numero)
        +registrar_devolucion()
        +consultar_prestamos()
        +listar_prestamos()
        +comprobante(numero)
        +pdf_comprobante(fila)
        +enviar_comprobante(fila, ruta)
    }
    RegistroBiblioteca <|-- Libro
    RegistroBiblioteca <|-- Usuario
    RegistroBiblioteca <|-- Prestamo
    ModuloLibros ..> Libro : consulta y muestra
    ModuloUsuarios ..> Usuario : consulta y muestra
    ModuloPrestamos ..> Prestamo : calcula y muestra estado
```

`RegistroBiblioteca` es abstracta y establece el método `mostrar`; `Libro`, `Usuario` y `Prestamo` lo implementan de forma diferente. Las consultas invocan ese método en los objetos correspondientes: es polimorfismo. Cada entidad mantiene atributos privados individuales; los módulos mantienen privada la referencia `__con`. En Python el doble guion aplica cambio de nombre, no es una barrera de seguridad absoluta. Los métodos de los módulos controlan las operaciones y la persistencia; los objetos de registro representan instantáneas de filas y no se sincronizan automáticamente tras un cambio en la base.

En el diagrama, la flecha con triángulo apunta a la clase padre. `RegistroBiblioteca` hereda de `ABC`; las tres clases de registros heredan directamente de `RegistroBiblioteca`, no unas de otras. Cada una implementa el método abstracto `mostrar` para su tipo y crea sus propios datos en `__init__`. Los módulos no son subclases de los registros: los utilizan para registrar y presentar información. La documentación técnica detalla cada relación y el recorrido de las llamadas.

El polimorfismo es de subtipo por sobrescritura: `mostrar` se implementa de forma distinta en `Libro`, `Usuario` y `Prestamo`. En la función general `mostrar`, una misma llamada a `registro.mostrar(etiquetas)` ejecuta la implementación de libro o usuario según el objeto creado. Para préstamos, las consultas llaman a la implementación de `Prestamo`. Cambian los campos que se leen y presentan y el formato de salida; mostrar no modifica los atributos ni los valores guardados.

## Modelo de datos y relaciones

```mermaid
erDiagram
    USUARIOS ||--o{ PRESTAMOS : realiza
    LIBROS ||--o{ PRESTAMOS : incluye
    LIBROS {
        TEXT id PK
        TEXT titulo
        TEXT autor
        TEXT genero
        TEXT fecha_publicacion
        TEXT estado
    }
    USUARIOS {
        TEXT documento PK
        TEXT nombre
        TEXT apellido
        TEXT direccion
        TEXT telefono
        TEXT correo
    }
    PRESTAMOS {
        INTEGER numero PK
        TEXT documento FK
        TEXT libro_id FK
        TEXT fecha_inicio
        TEXT fecha_devolucion
        INTEGER devuelto
    }
```

El préstamo referencia exactamente un usuario y un libro; cada usuario y libro puede tener cero o muchos préstamos históricos. Las fechas se guardan en formato ISO y se presentan como `dd/mm/aaaa`. El estado del préstamo no es una columna: se calcula con `devuelto`, la fecha pactada y la fecha actual. Si ya fue devuelto es `devuelto`; si no, es `vencido` desde el día siguiente a la fecha pactada y `vigente` hasta ese día inclusive.

## Reglas y decisiones de implementación

- Un libro nuevo inicia disponible; el usuario puede alternar disponible/en mantenimiento. Un libro prestado vuelve a disponible mediante la devolución, no con el cambio manual de estado.
- Se impide prestar si el usuario tiene cualquier préstamo sin devolver, incluso vencido; la especificación menciona préstamos vigentes y esta regla más restrictiva conserva la decisión de la primera entrega.
- La fecha de inicio es la fecha del equipo. La fecha pactada puede ser igual o posterior; la especificación no fija duración ni prohíbe que sean iguales.
- La comprobación y escritura del préstamo y del estado del libro se hacen en una transacción; la devolución también. El PDF y el correo se realizan después de confirmar el préstamo.
- Se normalizan textos a mayúsculas y tildes equivalentes; con tilde y sin tilde siguen siendo diferentes. `/CANCELAR` cancela una captura; `0` vuelve en menús y confirmaciones.
- La consulta de historial permite recorrer todas las páginas de 100, mientras las muestras generales están limitadas a 100.
- La conexión usa `BaseDeDatosAplicacion.db` en el directorio de trabajo; si no existe, se crean las tablas vacías. La estructura es compatible con la primera entrega; no hay migración automática de otras estructuras.
