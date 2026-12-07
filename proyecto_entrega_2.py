"""Gestión de biblioteca por consola. Python 3.9+, solo biblioteca estándar.

Diseño físico: SQLite conserva libros, usuarios y préstamos; el estado vencido
se calcula a partir de la fecha pactada. Los comprobantes se guardan en PDF.
"""
from abc import ABC, abstractmethod  # Define el contrato común de los registros.
import os  # Consulta variables de entorno para configurar el correo.
import json  # Lee la configuración del correo guardada en un archivo JSON.
import re  # Valida formatos de datos mediante expresiones regulares.
import sqlite3  # Permite trabajar con la base de datos SQLite.
import smtplib  # Envía los correos al servidor SMTP.
import ssl  # Protege la conexión con el servidor de correo.
import unicodedata  # Normaliza distintas formas de escribir tildes.
from datetime import date, datetime  # Manejan la fecha actual y validan fechas.
from email.message import EmailMessage  # Construye el correo y permite adjuntar el PDF.
from pathlib import Path  # Facilita el manejo de rutas de archivos y carpetas.

# Obtiene la carpeta que contiene este archivo Python.
CARPETA = Path(__file__).resolve().parent
BASE_DATOS = 'BaseDeDatosAplicacion.db'
COMPROBANTES = CARPETA / 'comprobantes'
CONFIGURACION_CORREO = CARPETA / 'configuracion_correo.json'


# Convierte un texto a mayúsculas y unifica las distintas formas de escribir una tilde.
def mayusculas(valor):
    """Normaliza tildes equivalentes y convierte letras Unicode a mayúsculas."""
    if valor is None:
        return None
    return unicodedata.normalize('NFC', unicodedata.normalize('NFC', valor).upper())


# Abre la base de datos y crea las tablas necesarias si todavía no existen.
def conectar(ruta=BASE_DATOS):
    conexion = sqlite3.connect(str(ruta))
    # Permite consultar cada columna por su nombre, por ejemplo fila["titulo"].
    conexion.row_factory = sqlite3.Row
    # UPPER de SQLite solo reconoce ASCII; se utiliza el upper Unicode de Python.
    conexion.create_function('UPPER', 1, mayusculas)
    # Activa la validación de relaciones: un préstamo debe tener libro y usuario existentes.
    conexion.execute('PRAGMA foreign_keys = ON')
    conexion.executescript('''
    CREATE TABLE IF NOT EXISTS libros (
        id TEXT PRIMARY KEY, titulo TEXT NOT NULL, autor TEXT NOT NULL,
        genero TEXT NOT NULL, fecha_publicacion TEXT NOT NULL,
        estado TEXT NOT NULL CHECK(estado IN ('disponible','prestado','en mantenimiento')));
    CREATE TABLE IF NOT EXISTS usuarios (
        documento TEXT PRIMARY KEY, nombre TEXT NOT NULL, apellido TEXT NOT NULL,
        direccion TEXT NOT NULL, telefono TEXT NOT NULL, correo TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS prestamos (
        numero INTEGER PRIMARY KEY AUTOINCREMENT,
        documento TEXT NOT NULL REFERENCES usuarios(documento),
        libro_id TEXT NOT NULL REFERENCES libros(id),
        fecha_inicio TEXT NOT NULL, fecha_devolucion TEXT NOT NULL,
        devuelto INTEGER NOT NULL DEFAULT 0 CHECK(devuelto IN (0,1)));
    ''')
    return conexion


# Solicita un texto obligatorio, lo valida y lo convierte a mayúsculas.
def texto(etiqueta):
    while True:
        valor = input(etiqueta + ' (o /CANCELAR para volver): ').strip()
        valor = mayusculas(valor)
        if valor == '/CANCELAR':
            raise InterruptedError('cancelacion_solicitada')
        if valor and len(valor) <= 120 and all(c.isprintable() for c in valor):
            return valor
        print('Digite un valor válido de 1 a 120 caracteres imprimibles.')


# Solicita un número de documento o teléfono y acepta únicamente dígitos.
def digitos(etiqueta):
    # Los números de documento y teléfono se conservan como texto para mantener ceros iniciales.
    while True:
        valor = texto(etiqueta + ' (solo dígitos)')
        if re.fullmatch(r'[0-9]{1,30}', valor):
            return valor
        print('Digite un valor válido: use entre 1 y 30 dígitos, sin espacios ni signos.')


# Solicita una fecha válida en formato día/mes/año y la guarda en formato ISO.
def fecha(etiqueta):
    while True:
        valor = texto(etiqueta + ' (dd/mm/aaaa)')
        try:
            if not re.fullmatch(r'[0-9]{2}/[0-9]{2}/[0-9]{4}', valor):
                raise ValueError
            return datetime.strptime(valor, '%d/%m/%Y').date().isoformat()
        except ValueError:
            print('Digite una fecha válida en formato dd/mm/aaaa, por ejemplo 05/11/2026.')


# Convierte una fecha guardada en formato ISO al formato día/mes/año.
def fecha_visible(valor):
    return date.fromisoformat(valor).strftime('%d/%m/%Y')


# Comprueba si el correo tiene una estructura válida antes de guardarlo.
def correo_valido(valor):
    return bool(re.fullmatch(r'[A-Z0-9!#$%&*+/=?^_`{|}~-]+(?:\.[A-Z0-9!#$%&*+/=?^_`{|}~-]+)*@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+', valor.upper()))


# Solicita el correo hasta que el usuario digite uno con formato válido.
def pedir_correo():
    while True:
        valor = texto('Correo electrónico')
        if correo_valido(valor):
            return valor
        print('Digite un correo válido, por ejemplo USUARIO@EJEMPLO.COM.')


# Muestra los datos de un registro con etiquetas o avisa si no existe.
def mostrar(fila, etiquetas):
    if fila is None:
        print('Registro no encontrado.')
        return
    registro = Libro.desde_fila(fila) if etiquetas is ETIQUETAS_LIBRO or etiquetas[0][0] == 'id' else Usuario.desde_fila(fila)
    # Polimorfismo por sobrescritura: Python ejecuta Libro.mostrar o
    # Usuario.mostrar según el tipo concreto de registro, con la misma llamada.
    registro.mostrar(etiquetas)


ETIQUETAS_LIBRO = [('id','Identificador'), ('titulo','Título'), ('autor','Autor'),
                   ('genero','Género'), ('fecha_publicacion','Fecha de publicación'), ('estado','Estado')]
ETIQUETAS_USUARIO = [('documento','Documento'), ('nombre','Nombre'), ('apellido','Apellido'),
                     ('direccion','Dirección'), ('telefono','Teléfono'), ('correo','Correo')]


# Calcula si un préstamo está vigente, vencido o devuelto.
def estado_prestamo(fila, hoy=None):
    return Prestamo.desde_fila(fila).estado(hoy)



# Solicita el número de préstamo hasta que sea un entero positivo válido.
def numero_prestamo(operacion='consultar'):
    while True:
        valor = texto('Digite el número del préstamo que desea ' + operacion + ' (entero positivo)')
        # SQLite acepta enteros con signo de hasta 64 bits.
        if re.fullmatch(r'[0-9]{1,19}', valor) and 0 < int(valor) <= 9223372036854775807:
            return int(valor)
        print('Digite un número de préstamo válido: entero positivo hasta 9223372036854775807.')


# Presenta las opciones de un menú y ejecuta la opción elegida.
def menu(con, titulo, opciones):
    while True:
        print('\n' + titulo)
        for clave, (descripcion, _) in opciones.items():
            print(f'{clave}. {descripcion}')
        print('0. Volver' if titulo != 'MENÚ PRINCIPAL' else '0. Salir')
        opcion = input('Digite el número de la opción: ').strip().upper()
        if opcion == '0':
            return
        if opcion not in opciones:
            print('Digite una opción válida de las mostradas en el menú.'); continue
        try:
            opciones[opcion][1]()
        except InterruptedError as error:
            if error.args != ('cancelacion_solicitada',):
                raise
            con.rollback()
            mensajes = {
                ('LIBROS', '1'): 'No se registró el libro.',
                ('LIBROS', '2'): 'No se actualizó el estado del libro.',
                ('LIBROS', '3'): 'No se consultó la disponibilidad del libro.',
                ('LIBROS', '4'): 'No se consultaron los datos del libro.',
                ('USUARIOS', '1'): 'No se registró el usuario.',
                ('USUARIOS', '2'): 'No se actualizaron los datos de contacto.',
                ('USUARIOS', '3'): 'No se consultaron los datos del usuario.',
                ('PRÉSTAMOS', '1'): 'No se registró el préstamo.',
                ('PRÉSTAMOS', '2'): 'No se registró la devolución.',
                ('PRÉSTAMOS', '3'): 'No se consultaron los préstamos del usuario.',
                ('PRÉSTAMOS', '4'): 'No se generó ni se envió nuevamente el comprobante.',
            }
            print('Operación cancelada.', mensajes.get((titulo, opcion), 'No se completó la operación.'))
        except sqlite3.IntegrityError:
            con.rollback()
            print('No se pudo guardar: identificador duplicado o datos incompatibles.')
        except ValueError as error:
            con.rollback()
            print('No se pudo completar la operación:', error)
        except sqlite3.Error:
            con.rollback()
            print('No se pudo acceder a la base de datos. Intente nuevamente.')



# Libro, Usuario y Prestamo representan entidades del mundo de la biblioteca;
# ModuloLibros, ModuloUsuarios y ModuloPrestamos administran sus operaciones.
# Las entidades guardan sus campos particulares en atributos individuales;
# la clase padre define cómo deben presentarse, no cuáles campos debe tener
# cada entidad. Así cada una puede implementar mostrar con sus propios datos.
# Esta clase abstracta es una base común para los registros de la biblioteca.
# Hereda de ABC, que permite definir métodos abstractos; no se crea directamente
# un objeto de RegistroBiblioteca porque su método mostrar no está implementado.
# Libro, Usuario y Prestamo heredan de esta clase y cada uno implementa mostrar
# a su manera. Así, todos comparten la misma operación, pero presentan sus datos
# según su tipo. Esto es polimorfismo de subtipo mediante sobrescritura
# de métodos: cada hija implementa el método abstracto mostrar del padre.
class RegistroBiblioteca(ABC):
    # Obliga a las clases hijas a implementar su propia forma de mostrar datos.
    @abstractmethod
    def mostrar(self, etiquetas=None):
        """Presenta el registro según su tipo."""
        # self representa el objeto; etiquetas permite indicar qué campos mostrar.
        # pass deja el método vacío porque cada clase hija define su comportamiento.
        pass


# Libro hereda de RegistroBiblioteca: el nombre entre paréntesis indica su clase
# padre. Cumple el contrato heredado al implementar mostrar para un libro.
# Sus atributos son propios de cada objeto Libro, no se heredan del padre.
class Libro(RegistroBiblioteca):
    # Crea un libro a partir de sus datos; un libro nuevo empieza disponible.
    def __init__(self, identificador, titulo, autor, genero, fecha_publicacion, estado='disponible'):
        self.__identificador = identificador
        self.__titulo = titulo
        self.__autor = autor
        self.__genero = genero
        self.__fecha_publicacion = fecha_publicacion
        self.__estado = estado

    # @classmethod indica que este método recibe la clase en cls, en lugar de
    # recibir un objeto en self. Así se puede llamar Libro.desde_fila(fila)
    # sin tener un libro creado previamente.
    # cls(...) llama al constructor de la clase y crea un objeto con los datos
    # de la fila de SQLite. Si una subclase heredara este método y lo llamara,
    # cls representaría esa subclase, siempre que acepte estos argumentos.
    # Libro hereda de RegistroBiblioteca (herencia simple), pero desde_fila
    # se define aquí: no sobrescribe un método de esa clase padre. El
    # polimorfismo por sobrescritura está en mostrar(), no en este método.
    @classmethod
    def desde_fila(cls, fila):
        return cls(fila['id'], fila['titulo'], fila['autor'], fila['genero'], fila['fecha_publicacion'], fila['estado'])

    # Entrega los valores en el orden requerido para guardar un libro.
    def datos_para_guardar(self):
        return (self.__identificador, self.__titulo, self.__autor, self.__genero, self.__fecha_publicacion, self.__estado)

    # Sobrescribe mostrar del padre: presenta identificador, título, autor,
    # género, fecha y estado, o solo los campos solicitados en etiquetas.
    def mostrar(self, etiquetas=None):
        campos = {'id': self.__identificador, 'titulo': self.__titulo, 'autor': self.__autor,
                  'genero': self.__genero, 'fecha_publicacion': self.__fecha_publicacion, 'estado': self.__estado}
        for campo, etiqueta in (etiquetas or ETIQUETAS_LIBRO):
            valor = campos[campo]
            if campo == 'fecha_publicacion':
                valor = fecha_visible(valor)
            print(f'{etiqueta}: {valor}')


# Usuario hereda de RegistroBiblioteca e implementa mostrar con sus propios
# campos. No hereda los datos de Libro: ambas son clases hijas independientes.
class Usuario(RegistroBiblioteca):
    # Crea un usuario con sus datos de identificación y contacto.
    def __init__(self, documento, nombre, apellido, direccion, telefono, correo):
        self.__documento = documento
        self.__nombre = nombre
        self.__apellido = apellido
        self.__direccion = direccion
        self.__telefono = telefono
        self.__correo = correo

    # @classmethod recibe la clase en cls, no un objeto en self; por eso se
    # puede llamar Usuario.desde_fila(fila) sin crear antes un usuario.
    # cls(...) llama al constructor con los campos de la fila de SQLite. Si
    # una subclase heredara este método, cls sería esa subclase, siempre que
    # su constructor acepte estos argumentos.
    # Usuario hereda de RegistroBiblioteca (herencia simple), pero este método
    # se define aquí y no sobrescribe uno del padre. El polimorfismo por
    # sobrescritura se aplica en mostrar().
    @classmethod
    def desde_fila(cls, fila):
        return cls(fila['documento'], fila['nombre'], fila['apellido'], fila['direccion'], fila['telefono'], fila['correo'])

    # Entrega los valores en el orden requerido para guardar un usuario.
    def datos_para_guardar(self):
        return (self.__documento, self.__nombre, self.__apellido, self.__direccion, self.__telefono, self.__correo)

    # Sobrescribe mostrar del padre: presenta documento, nombre, apellido,
    # dirección, teléfono y correo, o los campos solicitados en etiquetas.
    def mostrar(self, etiquetas=None):
        campos = {'documento': self.__documento, 'nombre': self.__nombre, 'apellido': self.__apellido,
                  'direccion': self.__direccion, 'telefono': self.__telefono, 'correo': self.__correo}
        for campo, etiqueta in (etiquetas or ETIQUETAS_USUARIO):
            print(f'{etiqueta}: {campos[campo]}')


# Prestamo hereda de RegistroBiblioteca. Implementa mostrar para préstamos y
# añade estado, un método propio que calcula si está vigente, vencido o devuelto.
class Prestamo(RegistroBiblioteca):
    # Crea un préstamo; el número lo asigna la base al guardarlo.
    def __init__(self, documento, libro_id, fecha_inicio, fecha_devolucion, numero=None, devuelto=0, titulo=None):
        self.__documento = documento
        self.__libro_id = libro_id
        self.__fecha_inicio = fecha_inicio
        self.__fecha_devolucion = fecha_devolucion
        self.__numero = numero
        self.__devuelto = devuelto
        self.__titulo = titulo

    # @classmethod recibe la clase en cls, no un objeto en self; por eso se
    # puede llamar Prestamo.desde_fila(fila) sin crear antes un préstamo.
    # cls(...) llama al constructor con los datos de SQLite. El título es
    # opcional porque algunas consultas no lo incluyen en la fila.
    # Si una subclase heredara este método, cls sería esa subclase, siempre
    # que su constructor acepte estos argumentos.
    # Prestamo hereda de RegistroBiblioteca (herencia simple), pero este método
    # se define aquí y no sobrescribe uno del padre. El polimorfismo por
    # sobrescritura se aplica en mostrar().
    @classmethod
    def desde_fila(cls, fila):
        titulo = fila['titulo'] if 'titulo' in fila.keys() else None
        return cls(fila['documento'], fila['libro_id'], fila['fecha_inicio'], fila['fecha_devolucion'],
                   fila['numero'], fila['devuelto'], titulo)

    # Entrega los datos que se insertan antes de que SQLite asigne el número.
    def datos_para_guardar(self):
        return (self.__documento, self.__libro_id, self.__fecha_inicio, self.__fecha_devolucion)

    # Calcula el estado según la devolución y la fecha actual o indicada.
    def estado(self, hoy=None):
        if self.__devuelto:
            return 'devuelto'
        return 'vencido' if date.fromisoformat(self.__fecha_devolucion) < (hoy or date.today()) else 'vigente'

    # Sobrescribe mostrar del padre: presenta datos del préstamo y su estado
    # calculado. Si etiquetas es 'historial', incluye título y fechas; de lo
    # contrario muestra documento, libro y estado en el formato de muestra.
    def mostrar(self, etiquetas=None):
        if etiquetas == 'historial':
            print(f"Préstamo {self.__numero} | {self.__titulo} ({self.__libro_id}) | "
                  f"{fecha_visible(self.__fecha_inicio)} a {fecha_visible(self.__fecha_devolucion)} | {self.estado()}")
        else:
            print(f"Préstamo: {self.__numero} | Documento: {self.__documento} | "
                  f"Libro: {self.__libro_id} - {self.__titulo} | Estado: {self.estado()}")



# Administra las operaciones sobre libros; no representa un libro individual.
# Guarda la conexión y usa objetos Libro al consultar información.
class ModuloLibros:
    def __init__(self, conexion):
        self.__con = conexion

    # Registra un libro disponible.
    def registrar_libro(self):
        libro = Libro(texto('Identificador'), texto('Título'), texto('Autor'), texto('Género'), fecha('Fecha de publicación'))
        datos = libro.datos_para_guardar()
        if self.__con.execute('SELECT 1 FROM libros WHERE UPPER(id) = UPPER(?)', (datos[0],)).fetchone():
            raise ValueError('Ya existe un libro con ese identificador.')
        self.__con.execute('INSERT INTO libros VALUES (?, ?, ?, ?, ?, ?)', datos)
        self.__con.commit()
        print('Libro registrado como disponible.')

    # Cambia el estado permitido de un libro.
    def actualizar_estado(self):
        identificador = texto('Digite el identificador del libro cuyo estado desea modificar')
        libro = self.__con.execute('SELECT * FROM libros WHERE UPPER(id) = UPPER(?)', (identificador,)).fetchone()
        if not libro:
            print('Libro no encontrado.'); return
        print(f"Estado actual del libro: {libro['estado']}")
        if libro['estado'] == 'prestado':
            print('Registre la devolución en el módulo de préstamos para que el libro vuelva a estar disponible.')
            return
        nuevo_estado = 'en mantenimiento' if libro['estado'] == 'disponible' else 'disponible'
        print(f'1. Cambiar a {nuevo_estado}')
        print('0. Cancelar')
        while True:
            opcion = input('Digite 1 para cambiar el estado o 0 para cancelar: ').strip().upper()
            if opcion in ('0', '1'):
                break
            print('Digite 1 para cambiar el estado o 0 para cancelar.')
        if opcion == '0':
            print('Cambio cancelado. No se actualizó el estado del libro.')
            return
        self.__con.execute('UPDATE libros SET estado = ? WHERE id = ?', (nuevo_estado, libro['id']))
        self.__con.commit()
        print('Estado actualizado.')

    # Consulta los datos o disponibilidad.
    def consultar_libro(self, solo_estado=False):
        libro = self.__con.execute('SELECT * FROM libros WHERE UPPER(id) = UPPER(?)', (texto('Digite el identificador del libro que desea consultar'),)).fetchone()
        mostrar(libro, [('id','Identificador'), ('titulo','Título'), ('estado','Estado')] if solo_estado else ETIQUETAS_LIBRO)

    # Muestra una muestra del catálogo.
    def listar_libros(self):
        """Muestra una muestra de hasta 100 libros para encontrar sus identificadores."""
        filas = self.__con.execute('SELECT id, titulo, autor, estado FROM libros ORDER BY titulo, id LIMIT 100').fetchall()
        if not filas:
            print('No hay libros registrados en el catálogo.')
            return
        print('\nMUESTRA DEL CATÁLOGO (máximo 100 libros)')
        for libro in filas:
            print(f"Identificador: {libro['id']} | Título: {libro['titulo']} | Autor: {libro['autor']} | Estado: {libro['estado']}")


# Administra las operaciones sobre usuarios; no representa un usuario individual.
# Guarda la conexión y usa objetos Usuario al consultar información.
class ModuloUsuarios:
    def __init__(self, conexion):
        self.__con = conexion

    # Registra los datos de un usuario.
    def registrar_usuario(self):
        usuario = Usuario(digitos('Documento'), texto('Nombre'), texto('Apellido'), texto('Dirección'), digitos('Teléfono'), pedir_correo())
        self.__con.execute('INSERT INTO usuarios VALUES (?, ?, ?, ?, ?, ?)', usuario.datos_para_guardar())
        self.__con.commit()
        print('Usuario registrado.')

    # Actualiza un dato de contacto.
    def actualizar_contacto(self):
        documento = digitos('Digite el documento del usuario cuyo contacto desea modificar')
        usuario = self.__con.execute('SELECT * FROM usuarios WHERE UPPER(documento) = UPPER(?)', (documento,)).fetchone()
        if not usuario:
            print('Usuario no encontrado.'); return
        print(f"Usuario: {usuario['nombre']} {usuario['apellido']} | Documento: {usuario['documento']}")
        print(f"1. Modificar dirección actual: {usuario['direccion']}")
        print(f"2. Modificar teléfono actual: {usuario['telefono']}")
        print(f"3. Modificar correo actual: {usuario['correo']}")
        print('0. Cancelar')
        while True:
            opcion = input('Digite el número del dato que desea modificar o 0 para cancelar: ').strip().upper()
            if opcion in ('0', '1', '2', '3'):
                break
            print('Digite 1, 2, 3 o 0 para cancelar.')
        if opcion == '0':
            print('Cambio cancelado. No se actualizaron los datos de contacto.'); return
        if opcion == '1':
            self.__con.execute('UPDATE usuarios SET direccion = ? WHERE documento = ?',
                        (texto('Digite la nueva dirección'), usuario['documento']))
        elif opcion == '2':
            self.__con.execute('UPDATE usuarios SET telefono = ? WHERE documento = ?',
                        (digitos('Digite el nuevo teléfono'), usuario['documento']))
        else:
            self.__con.execute('UPDATE usuarios SET correo = ? WHERE documento = ?',
                        (pedir_correo(), usuario['documento']))
        self.__con.commit()
        print('Contacto actualizado.')

    # Consulta un usuario por documento.
    def consultar_usuario(self):
        mostrar(self.__con.execute('SELECT * FROM usuarios WHERE UPPER(documento) = UPPER(?)', (digitos('Digite el documento del usuario que desea consultar'),)).fetchone(), ETIQUETAS_USUARIO)

    # Muestra una muestra de usuarios.
    def listar_usuarios(self):
        """Muestra hasta 100 usuarios para localizar su número de documento."""
        filas = self.__con.execute('SELECT documento, nombre, apellido FROM usuarios ORDER BY apellido, nombre, documento LIMIT 100').fetchall()
        if not filas:
            print('No hay usuarios registrados.')
            return
        print('\nMUESTRA DE USUARIOS (máximo 100 usuarios)')
        for usuario in filas:
            print(f"Documento: {usuario['documento']} | Nombre: {usuario['nombre']} {usuario['apellido']}")


# Administra préstamos y devoluciones; no representa un préstamo individual.
# Guarda la conexión y usa objetos Prestamo para calcular y mostrar su estado.
class ModuloPrestamos:
    def __init__(self, conexion):
        self.__con = conexion

    # Valida y guarda el préstamo en una transacción.
    def crear_prestamo(self, documento, libro_id, inicio, devolucion):
        """Valida y registra préstamo y cambio de estado en una misma transacción."""
        if date.fromisoformat(devolucion) < date.fromisoformat(inicio):
            raise ValueError('La fecha de devolución no puede ser anterior a la de inicio.')
        with self.__con:
            # Adquirir el bloqueo de escritura antes de comprobar disponibilidad.
            self.__con.execute('BEGIN IMMEDIATE')
            usuario = self.__con.execute('SELECT 1 FROM usuarios WHERE UPPER(documento) = UPPER(?)', (documento,)).fetchone()
            libro = self.__con.execute('SELECT id, estado FROM libros WHERE UPPER(id) = UPPER(?)', (libro_id,)).fetchone()
            if not usuario:
                raise ValueError('Usuario no encontrado.')
            if not libro:
                raise ValueError('Libro no encontrado.')
            if libro['estado'] == 'prestado':
                raise ValueError('El libro está en préstamo.')
            if libro['estado'] != 'disponible':
                raise ValueError('El libro está en mantenimiento y no está disponible.')
            if self.__con.execute('SELECT 1 FROM prestamos WHERE libro_id = ? AND devuelto = 0', (libro['id'],)).fetchone():
                raise ValueError('El libro está en préstamo.')
            if self.__con.execute('SELECT 1 FROM prestamos WHERE UPPER(documento) = UPPER(?) AND devuelto = 0', (documento,)).fetchone():
                raise ValueError('El usuario tiene un préstamo sin devolver.')
            prestamo = Prestamo(documento, libro['id'], inicio, devolucion)
            cursor = self.__con.execute('INSERT INTO prestamos(documento, libro_id, fecha_inicio, fecha_devolucion) VALUES (?, ?, ?, ?)',
                                 prestamo.datos_para_guardar())
            self.__con.execute("UPDATE libros SET estado = 'prestado' WHERE id = ?", (libro['id'],))
            return cursor.lastrowid

    # Busca la información completa del préstamo.
    def datos_prestamo(self, numero):
        return self.__con.execute('''SELECT p.*, u.nombre, u.apellido, u.direccion, u.telefono, u.correo,
                              l.titulo, l.autor FROM prestamos p
                              JOIN usuarios u ON u.documento = p.documento
                              JOIN libros l ON l.id = p.libro_id WHERE p.numero = ?''', (numero,)).fetchone()

    # Construye el comprobante PDF.
    def pdf_comprobante(self, fila):
        """Construye un PDF de una página con Helvetica, sin dependencias externas."""
        COMPROBANTES.mkdir(exist_ok=True)
        lineas = ['COMPROBANTE DE PRESTAMO', '', f"Número de préstamo: {fila['numero']}",
                  f"Usuario: {fila['nombre']} {fila['apellido']}", f"Dirección: {fila['direccion']}",
                  f"Teléfono: {fila['telefono']}", f"Correo: {fila['correo']}", '',
                  f"Título: {fila['titulo']}", f"Autor: {fila['autor']}",
                  f"Fecha de inicio: {fecha_visible(fila['fecha_inicio'])}",
                  f"Fecha de devolución: {fecha_visible(fila['fecha_devolucion'])}", '',
                  f"Estado: {estado_prestamo(fila)}"]
        # Ajustar líneas largas para evitar que desborden la página.
        import textwrap
        lineas = [trozo for linea in lineas for trozo in (textwrap.wrap(linea, width=78, break_long_words=True) or [''])]
        operaciones = [b'BT /F1 11 Tf 45 800 Td 15 TL']
        for linea in lineas:
            contenido = linea.encode('cp1252', 'replace').replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)')
            operaciones.append(b'(' + contenido + b') Tj T*')
        operaciones.append(b'ET')
        flujo = b'\n'.join(operaciones)
        objetos = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
                   b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
                   b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
                   b'<< /Length ' + str(len(flujo)).encode() + b' >>\nstream\n' + flujo + b'\nendstream']
        pdf = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
        posiciones = [0]
        for indice, objeto in enumerate(objetos, 1):
            posiciones.append(len(pdf)); pdf.extend(f'{indice} 0 obj\n'.encode() + objeto + b'\nendobj\n')
        inicio_xref = len(pdf)
        pdf.extend(f'xref\n0 {len(posiciones)}\n0000000000 65535 f \n'.encode())
        for posicion in posiciones[1:]:
            pdf.extend(f'{posicion:010d} 00000 n \n'.encode())
        pdf.extend(f'trailer\n<< /Size {len(posiciones)} /Root 1 0 R >>\nstartxref\n{inicio_xref}\n%%EOF\n'.encode())
        ruta = COMPROBANTES / f'prestamo_{fila["numero"]}.pdf'
        ruta.write_bytes(pdf)
        return ruta

    # Envía el PDF mediante SMTP.
    def enviar_comprobante(self, fila, ruta):
        # Una configuración completa en variables de entorno tiene prioridad sobre el archivo local.
        host = os.environ.get('BIBLIOTECA_SMTP_HOST', '').strip()
        usuario = os.environ.get('BIBLIOTECA_SMTP_USUARIO', '').strip()
        clave = os.environ.get('BIBLIOTECA_SMTP_CLAVE', '')
        if all((host, usuario, clave)):
            puerto = int(os.environ.get('BIBLIOTECA_SMTP_PUERTO', '587'))
            remitente = os.environ.get('BIBLIOTECA_SMTP_REMITENTE', usuario).strip()
        else:
            try:
                with CONFIGURACION_CORREO.open(encoding='utf-8') as archivo:
                    configuracion = json.load(archivo)
                host = configuracion['host'].strip()
                usuario = configuracion['usuario'].strip()
                clave = configuracion['clave']
                remitente = configuracion.get('remitente', '').strip() or usuario
                puerto = int(configuracion.get('puerto', 587))
                if not all(isinstance(dato, str) and dato for dato in (host, usuario, clave, remitente)):
                    raise ValueError('Configuración incompleta')
            except (OSError, KeyError, TypeError, AttributeError, ValueError) as error:
                raise ValueError('Revise la configuración local del correo según el README.') from error
        if not 1 <= puerto <= 65535:
            raise ValueError('Puerto SMTP inválido.')
        mensaje = EmailMessage()
        mensaje['Subject'] = f'Comprobante de préstamo {fila["numero"]}'
        mensaje['From'] = remitente
        mensaje['To'] = fila['correo']
        mensaje.set_content('Adjuntamos el comprobante de su préstamo bibliotecario.')
        mensaje.add_attachment(ruta.read_bytes(), maintype='application', subtype='pdf', filename=ruta.name)
        contexto = ssl.create_default_context()
        if puerto == 465:
            with smtplib.SMTP_SSL(host, puerto, timeout=20, context=contexto) as servidor:
                servidor.login(usuario, clave); servidor.send_message(mensaje)
        else:
            with smtplib.SMTP(host, puerto, timeout=20) as servidor:
                servidor.ehlo(); servidor.starttls(context=contexto); servidor.ehlo()
                servidor.login(usuario, clave); servidor.send_message(mensaje)

    # Genera y envía el comprobante.
    def comprobante(self, numero):
        fila = self.datos_prestamo(numero)
        if not fila:
            print('Préstamo no encontrado.'); return
        try:
            ruta = self.pdf_comprobante(fila)
            print('Comprobante PDF generado:', ruta.name)
            self.enviar_comprobante(fila, ruta)
            print('Comprobante enviado a', fila['correo'])
        except (OSError, ValueError, smtplib.SMTPException):
            print('No fue posible generar o enviar el comprobante. Revise la configuración y vuelva a intentarlo.')
            print('El préstamo se conserva. Puede reintentar el envío del comprobante desde el menú de préstamos.')

    # Captura y registra el préstamo.
    def registrar_prestamo(self):
        documento = digitos('Digite el documento del usuario que solicita el préstamo')
        libro = texto('Digite el identificador del libro que desea prestar')
        inicio = date.today().isoformat()
        print('Fecha de inicio del préstamo:', fecha_visible(inicio))
        while True:
            devolucion = fecha('Fecha de devolución')
            if devolucion >= inicio:
                break
            print('Digite una fecha de devolución igual o posterior a la fecha de inicio (dd/mm/aaaa).')
        numero = self.crear_prestamo(documento, libro, inicio, devolucion)
        print('Préstamo registrado con número', numero)
        self.comprobante(numero)

    # Registra una devolución en una transacción.
    def devolver(self, numero):
        with self.__con:
            self.__con.execute('BEGIN IMMEDIATE')
            fila = self.__con.execute('SELECT * FROM prestamos WHERE numero = ?', (numero,)).fetchone()
            if not fila:
                raise ValueError('Préstamo no encontrado.')
            if fila['devuelto']:
                raise ValueError('El préstamo ya fue devuelto.')
            self.__con.execute('UPDATE prestamos SET devuelto = 1 WHERE numero = ?', (numero,))
            self.__con.execute("UPDATE libros SET estado = 'disponible' WHERE id = ?", (fila['libro_id'],))
        print('Devolución registrada; libro disponible.')

    # Solicita y confirma la devolución.
    def registrar_devolucion(self):
        numero = numero_prestamo('devolver')
        fila = self.datos_prestamo(numero)
        if not fila:
            print('Préstamo no encontrado.'); return
        estado = estado_prestamo(fila)
        print(f"Préstamo: {numero} | Usuario: {fila['nombre']} {fila['apellido']} | Libro: {fila['titulo']}")
        print(f'Estado actual del préstamo: {estado}')
        if estado == 'devuelto':
            print('El préstamo ya fue devuelto.'); return
        print('1. Registrar devolución y marcar el libro disponible')
        print('0. Cancelar')
        while True:
            opcion = input('Digite 1 para registrar la devolución o 0 para cancelar: ').strip().upper()
            if opcion in ('0', '1'):
                break
            print('Digite 1 para registrar la devolución o 0 para cancelar.')
        if opcion == '0':
            print('Devolución cancelada. No se registró la devolución.'); return
        self.devolver(numero)

    # Muestra el historial completo por páginas.
    def consultar_prestamos(self):
        documento = digitos('Digite el documento del usuario cuyos préstamos desea consultar')
        if not self.__con.execute('SELECT 1 FROM usuarios WHERE UPPER(documento) = UPPER(?)', (documento,)).fetchone():
            print('Usuario no encontrado.'); return
        ultimo_numero = None
        pagina = 1
        while True:
            if ultimo_numero is None:
                filas = self.__con.execute('''SELECT p.*, l.titulo FROM prestamos p JOIN libros l ON l.id = p.libro_id
                                       WHERE p.documento = ? ORDER BY p.numero DESC LIMIT 100''', (documento,)).fetchall()
            else:
                filas = self.__con.execute('''SELECT p.*, l.titulo FROM prestamos p JOIN libros l ON l.id = p.libro_id
                                       WHERE p.documento = ? AND p.numero < ? ORDER BY p.numero DESC LIMIT 100''',
                                    (documento, ultimo_numero)).fetchall()
            if not filas:
                print('El usuario no tiene préstamos.' if pagina == 1 else 'No hay más préstamos.')
                return
            print(f'Página {pagina}: hasta 100 préstamos, más recientes primero.')
            for fila in filas:
                # Usa la implementación de mostrar de Prestamo para el historial.
                Prestamo.desde_fila(fila).mostrar('historial')
            ultimo_numero = filas[-1]['numero']
            hay_mas = self.__con.execute('SELECT 1 FROM prestamos WHERE documento = ? AND numero < ? LIMIT 1',
                                  (documento, ultimo_numero)).fetchone()
            if not hay_mas:
                print('Fin del historial de préstamos.')
                return
            print('1. Ver los siguientes préstamos')
            print('0. Volver al menú')
            while True:
                opcion = input('Digite 1 para continuar o 0 para volver: ').strip().upper()
                if opcion in ('0', '1'):
                    break
                print('Digite 1 para continuar o 0 para volver.')
            if opcion == '0':
                return
            pagina += 1

    # Muestra una muestra de préstamos.
    def listar_prestamos(self):
        """Muestra hasta 100 préstamos recientes, incluidos sus identificadores."""
        filas = self.__con.execute('''SELECT p.*, l.titulo FROM prestamos p
                               JOIN libros l ON l.id = p.libro_id
                               ORDER BY p.numero DESC LIMIT 100''').fetchall()
        if not filas:
            print('No hay préstamos registrados.')
            return
        print('\nMUESTRA DE PRÉSTAMOS (máximo 100, más recientes primero)')
        for fila in filas:
            # El mismo método de Prestamo usa aquí el formato de muestra.
            Prestamo.desde_fila(fila).mostrar()


# Crea los módulos, presenta los menús y cierra la conexión al terminar.
def main():
    con = conectar()
    try:
        libros = ModuloLibros(con)
        usuarios = ModuloUsuarios(con)
        prestamos = ModuloPrestamos(con)
        opciones_libros = {'1': ('Registrar libro', libros.registrar_libro),
                  '2': ('Actualizar estado', libros.actualizar_estado),
                  '3': ('Consultar disponibilidad', lambda: libros.consultar_libro(True)),
                  '4': ('Consultar datos', libros.consultar_libro),
                  '5': ('Consultar muestra del catálogo (hasta 100 libros)', libros.listar_libros)}
        opciones_usuarios = {'1': ('Crear usuario', usuarios.registrar_usuario),
                    '2': ('Actualizar contacto', usuarios.actualizar_contacto),
                    '3': ('Consultar usuario', usuarios.consultar_usuario),
                    '4': ('Consultar muestra de usuarios (hasta 100)', usuarios.listar_usuarios)}
        opciones_prestamos = {'1': ('Registrar préstamo', prestamos.registrar_prestamo),
                     '2': ('Registrar devolución', prestamos.registrar_devolucion),
                     '3': ('Consultar préstamos de usuario', prestamos.consultar_prestamos),
                     '4': ('Generar y enviar comprobante nuevamente', lambda: prestamos.comprobante(numero_prestamo('generar y enviar nuevamente'))),
                     '5': ('Consultar muestra de préstamos (hasta 100)', prestamos.listar_prestamos)}
        menu(con, 'MENÚ PRINCIPAL', {'1': ('Libros', lambda: menu(con, 'LIBROS', opciones_libros)),
                                     '2': ('Usuarios', lambda: menu(con, 'USUARIOS', opciones_usuarios)),
                                     '3': ('Préstamos', lambda: menu(con, 'PRÉSTAMOS', opciones_prestamos))})
    except (EOFError, KeyboardInterrupt):
        print('\nPrograma finalizado.')
    finally:
        con.close()


if __name__ == '__main__':
    main()
