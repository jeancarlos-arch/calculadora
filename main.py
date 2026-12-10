"""Calculadora con historial estilo científico en Kivy."""

import ast
import operator
import re

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

TEMA = {
    "fondo": (0.10, 0.13, 0.18, 1),
    "panel": (0.08, 0.10, 0.14, 1),
    "btn_bar": (0.18, 0.22, 0.30, 1),
    "papel": (0.84, 0.88, 0.82, 1),
    "papel_act": (0.91, 0.94, 0.88, 1),
    "linea": (0.60, 0.65, 0.60, 1),
    "tinta": (0.10, 0.13, 0.18, 1),
    "tinta_suave": (0.35, 0.40, 0.38, 1),
}

# tipo de tecla: (cara, borde, texto)
ESTILOS = {
    "num": ((0.81, 0.85, 0.89, 1), (0.53, 0.58, 0.66, 1), (0.10, 0.13, 0.18, 1)),
    "op":  ((0.18, 0.56, 0.51, 1), (0.11, 0.36, 0.33, 1), (0.95, 1.00, 0.99, 1)),
    "eq":  ((0.94, 0.65, 0.23, 1), (0.66, 0.42, 0.07, 1), (0.16, 0.11, 0.02, 1)),
    "clr": ((0.85, 0.39, 0.35, 1), (0.56, 0.22, 0.19, 1), (1.00, 0.96, 0.95, 1)),
}

TECLAS = [
    "C", "(", ")", "÷",
    "7", "8", "9", "×",
    "4", "5", "6", "-",
    "1", "2", "3", "+",
    "0", ".", "DEL", "=",
]
SIMBOLOS = {"×": "*", "÷": "/"}
OPERADORES = "+-*/"
_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_nodo(nodo):
    if isinstance(nodo, ast.Expression):
        return _eval_nodo(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)) and not isinstance(nodo.value, bool):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPS:
        return _OPS[type(nodo.op)](_eval_nodo(nodo.left), _eval_nodo(nodo.right))
    if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in (ast.USub, ast.UAdd):
        return _OPS[type(nodo.op)](_eval_nodo(nodo.operand))
    raise ValueError("Expresión no válida")


def calcular(texto):
    """Evalúa de forma segura y devuelve el resultado formateado."""
    valor = _eval_nodo(ast.parse(texto, mode="eval"))
    if valor == 0:
        return "0"
    if isinstance(valor, float):
        if valor.is_integer() and abs(valor) < 1e12:
            return str(int(valor))
        if abs(valor) >= 1e10 or abs(valor) < 1e-6:
            return f"{valor:.10g}"
        return f"{round(valor, 10):.10f}".rstrip("0").rstrip(".")
    return str(valor)


def bonito(texto):
    return texto.replace("*", "×").replace("/", "÷")


def pintar_fondo(widget, color, linea=None):
    with widget.canvas.before:
        Color(*color)
        rect = Rectangle()
        sep = None
        if linea:
            Color(*linea)
            sep = Rectangle()

    def actualizar(*_):
        rect.pos, rect.size = widget.pos, widget.size
        if sep:
            sep.pos, sep.size = widget.pos, (widget.width, dp(1))

    widget.bind(pos=actualizar, size=actualizar)


def crear_etiqueta(texto, tamano, color, alineacion, negrita=False):
    lbl = Label(
        text=texto, font_size=sp(tamano), color=color,
        halign=alineacion, valign="middle", bold=negrita,
        shorten=True, shorten_from="left" if alineacion == "left" else "right",
    )
    lbl.bind(size=lbl.setter("text_size"))
    return lbl


class Fila(BoxLayout):
    """Fila base del historial (operación arriba, resultado abajo)."""

    def __init__(self, fondo, expr="", res="", activa=False, **kwargs):
        super().__init__(
            orientation="vertical", size_hint_y=None,
            height=dp(76), padding=(dp(12), dp(6)), **kwargs,
        )
        pintar_fondo(self, fondo, linea=TEMA["linea"])
        self.lbl_expr = crear_etiqueta(
            expr, 26 if activa else 20,
            TEMA["tinta"] if activa else TEMA["tinta_suave"], "left", negrita=activa,
        )
        self.lbl_res = crear_etiqueta(
            res, 22 if activa else 24,
            TEMA["tinta_suave"] if activa else TEMA["tinta"], "right", negrita=not activa,
        )
        self.add_widget(self.lbl_expr)
        self.add_widget(self.lbl_res)


class FilaHistorial(ButtonBehavior, Fila):
    def __init__(self, expr, res, al_tocar, **kwargs):
        super().__init__(fondo=TEMA["papel"], expr=bonito(expr), res=res, **kwargs)
        self.bind(on_release=lambda *_: al_tocar(res))


class BotonTecla(ButtonBehavior, Widget):
    """Tecla con relieve que reutiliza sus instrucciones gráficas."""

    def __init__(self, texto, **kwargs):
        super().__init__(**kwargs)
        tipo = "clr" if texto == "C" else "eq" if texto == "=" else "op" if texto in "+-×÷" else "num"
        cara, borde, color_texto = ESTILOS[tipo]
        radio = [dp(10)]
        with self.canvas.before:
            Color(*borde)
            self._borde = RoundedRectangle(radius=radio)
            Color(*cara)
            self._cara = RoundedRectangle(radius=radio)
        self.etiqueta = Label(
            text=texto, font_size=sp(24), bold=True,
            color=color_texto, halign="center", valign="middle",
        )
        self.add_widget(self.etiqueta)
        self.bind(pos=self._dibujar, size=self._dibujar, state=self._dibujar)

    def _dibujar(self, *_):
        prof = dp(6)
        alto = max(0, self.height - prof)
        y_cara = self.y + (dp(1) if self.state == "down" else prof)
        self._borde.pos, self._borde.size = (self.x, self.y), (self.width, alto)
        self._cara.pos, self._cara.size = (self.x, y_cara), (self.width, alto)
        self.etiqueta.pos, self.etiqueta.size = (self.x, y_cara), (self.width, alto)
        self.etiqueta.text_size = self.etiqueta.size


class Calculadora(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(10), **kwargs)
        self.expr = ""
        self.ans = None
        self._aviso_ev = None

        barra = BoxLayout(size_hint_y=None, height=dp(40))
        barra.add_widget(crear_etiqueta("Calculadora", 18, (1, 1, 1, 1), "left", negrita=True))
        borrar = Button(
            text="Borrar historial", size_hint_x=None, width=dp(150),
            background_normal="", background_color=TEMA["btn_bar"], font_size=sp(14),
        )
        borrar.bind(on_release=lambda *_: self.borrar_historial())
        barra.add_widget(borrar)
        self.add_widget(barra)

        self.scroll = ScrollView(size_hint_y=0.38, bar_width=dp(4))
        self.lista = GridLayout(cols=1, size_hint_y=None)
        self.lista.bind(minimum_height=self.lista.setter("height"))
        self.fila_actual = Fila(TEMA["papel_act"], activa=True)
        self.lista.add_widget(self.fila_actual)
        self.scroll.add_widget(self.lista)
        self.add_widget(self.scroll)

        teclado = GridLayout(cols=4, spacing=dp(10), padding=dp(10), size_hint_y=0.62)
        pintar_fondo(teclado, TEMA["panel"])
        for tecla_txt in TECLAS:
            tecla = BotonTecla(tecla_txt)
            tecla.bind(on_release=lambda _, t=tecla_txt: self.presionar(t))
            teclado.add_widget(tecla)
        self.add_widget(teclado)
        self.actualizar()

    def borrar_historial(self):
        for fila in list(self.lista.children):
            if fila is not self.fila_actual:
                self.lista.remove_widget(fila)
        self.ans = None
        self.actualizar()

    def reutilizar(self, resultado):
        if not self.expr or self.expr[-1] in OPERADORES + "(":
            self.expr += resultado
            self.actualizar()

    def presionar(self, tecla):
        if self._aviso_ev:
            self._aviso_ev.cancel()
            self._aviso_ev = None

        valor = SIMBOLOS.get(tecla, tecla)
        if valor == "C":
            self.expr = ""
        elif valor == "DEL":
            self.expr = self.expr[:-1]
        elif valor == "=":
            self.igual()
            return
        elif valor in OPERADORES:
            self.operador(valor)
        else:
            self.escribir(valor)
        self.actualizar()

    def operador(self, op):
        if not self.expr:
            if self.ans is not None:
                self.expr = self.ans + op
            elif op == "-":
                self.expr = "-"
            return
        if self.expr[-1] in OPERADORES:
            base = self.expr.rstrip(OPERADORES)
            if not base or (base[-1] == "(" and op != "-"):
                return
            self.expr = base + op
        elif self.expr[-1] != "(" or op == "-":
            self.expr += op

    def escribir(self, c):
        if c == ".":
            num = re.search(r"[0-9.]*$", self.expr).group()
            if "." in num:
                return
            if self.expr.endswith(")"):
                self.expr += "*"
            if not num:
                self.expr += "0"
        elif c == ")":
            if self.expr.count("(") <= self.expr.count(")"):
                return
        elif c == "(":
            if self.expr and (self.expr[-1].isdigit() or self.expr[-1] in ")."):
                self.expr += "*"
        elif c.isdigit():
            if re.search(r"(?:^|[+\-*/(])0$", self.expr):
                self.expr = self.expr[:-1]
            elif self.expr.endswith(")"):
                self.expr += "*"
        self.expr += c

    def igual(self):
        if not self.expr:
            return
        try:
            resultado = calcular(self.expr)
        except ZeroDivisionError:
            self.mostrar_aviso("No se puede dividir entre 0")
            return
        except Exception:
            self.mostrar_aviso("Operación no válida")
            return
        self.lista.add_widget(FilaHistorial(self.expr, resultado, self.reutilizar), index=1)
        self.ans = resultado
        self.expr = ""
        self.actualizar()

    def vista_previa(self):
        if not self.expr or self.expr[-1] in OPERADORES + "(":
            return ""
        try:
            res = calcular(self.expr)
            return "" if res == self.expr else f"= {res}"
        except Exception:
            return ""

    def mostrar_aviso(self, mensaje):
        self.fila_actual.lbl_res.text = mensaje
        self._aviso_ev = Clock.schedule_once(lambda *_: self.actualizar(), 1.8)

    def actualizar(self):
        self.fila_actual.lbl_expr.text = bonito(self.expr) if self.expr else "0"
        self.fila_actual.lbl_res.text = self.vista_previa()
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", 0), 0)


class CalculadoraApp(App):
    def build(self):
        self.title = "Calculadora"
        Window.clearcolor = TEMA["fondo"]
        return Calculadora()


if __name__ == "__main__":
    CalculadoraApp().run()
