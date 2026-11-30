import os

from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from game.engine import PIECE_NAMES, side_of
from ui.fonts import CHINESE_FONT


class XiangqiBoard(Widget):

    def __init__(self, game, on_square_tap, flipped=False, **kwargs):
            super().__init__(**kwargs)
            self.game = game
            self.on_square_tap = on_square_tap
            self.flipped = flipped
            self.selected = None
            self.legal_targets = []
            self.labels = []
            self.font = CHINESE_FONT
            self.bind(pos=self.redraw, size=self.redraw)

    def geometry(self):
        # Leave some space around the board
        margin = dp(20)

        # Calculate cell size based on available widget dimensions
        cell = min(
            (self.width - margin * 2) / 8,
            (self.height - margin * 2) / 9
        )

        cell = max(1, cell)

        # Center the chessboard inside the widget
        board_width = 8 * cell
        board_height = 9 * cell

        x0 = self.x + (self.width - board_width) / 2
        y0 = self.y + (self.height - board_height) / 2

        return cell, x0, y0

    def center(self,r,c):

        cell, x0, y0 = self.geometry()
        if self.flipped:
            return x0 + (8 - c) * cell, y0 + r * cell
        return x0 + c * cell, y0 + (9 - r) * cell

    def square_at(self,x,y):

        cell, x0, y0 = self.geometry()
        if self.flipped:
            c = 8 - round((x - x0) / cell)
            r = round((y - y0) / cell)
        else:
            c = round((x - x0) / cell)
            r = 9 - round((y - y0) / cell)
        if not (0 <= r < 10 and 0 <= c < 9):
            return None
        cx, cy = self.center(r, c)
        return (r, c) if abs(x - cx) < cell * 0.48 and abs(y - cy) < cell * 0.48 else None

    def redraw(self,*_):
        self.canvas.clear()
        for w in self.labels: self.remove_widget(w)
        self.labels=[]
        if self.width<2 or self.height<2: return
        cell,x0,y0=self.geometry()
        left,right=x0,x0+8*cell; bottom,top=y0,y0+9*cell
        with self.canvas:
            Color(.91,.76,.53,1); Rectangle(pos=self.pos,size=self.size)
            Color(.25,.15,.08,1)
            Line(rectangle=(left-cell*.17,bottom-cell*.17,8*cell+cell*.34,9*cell+cell*.34),width=1.4)

            for c in range(9):
                x = x0 + c * cell

                # Bottom player's half
                Line(
                    points=[x, bottom, x, y0 + 4 * cell],
                    width=1.0
                )

                # Top player's half
                Line(
                    points=[x, y0 + 5 * cell, x, top],
                    width=1.0
                )
            for r in range(10):
                y=y0+r*cell; Line(points=[left,y,right,y],width=1.0)
            # Palace diagonals.
            for ya in (0,7):
                Line(points=[x0+3*cell,y0+ya*cell,x0+5*cell,y0+(ya+2)*cell],width=1)
                Line(points=[x0+5*cell,y0+ya*cell,x0+3*cell,y0+(ya+2)*cell],width=1)
            if self.selected:
                px,py=self.center(*self.selected)
                Color(.15,.55,.18,.23); Rectangle(pos=(px-cell*.46,py-cell*.46),size=(cell*.92,cell*.92))
            for r,c in self.legal_targets:
                px,py=self.center(r,c)
                Color(.12,.48,.18,.75); Ellipse(pos=(px-cell*.09,py-cell*.09),size=(cell*.18,cell*.18))
            for r in range(10):
                for c in range(9):
                    p=self.game.board[r][c]
                    if p=="." : continue
                    px,py=self.center(r,c)
                    Color(.97,.89,.72,1); Ellipse(pos=(px-cell*.43,py-cell*.43),size=(cell*.86,cell*.86))
                    Color(*((.72,.06,.04,1) if side_of(p)=="red" else (.12,.12,.12,1)))
                    Line(circle=(px,py,cell*.405),width=1.6)

        # ==========================================
        # River divider: between Red and Black
        # ==========================================
        river_y = y0 + 4.5 * cell

        # river_labels = [
        #     ("楚河", 2.0),  # Chu River
        #     ("漢界", 6.0),  # Han Border
        # ]

        river_labels = (
            [("漢界", 2.0), ("楚河", 6.0)]
            if self.flipped
            else [("楚河", 2.0), ("漢界", 6.0)]
        )

        for text, column in river_labels:
            cx = x0 + column * cell

            label = Label(
                text=text,
                font_name=self.font,
                font_size=cell * 0.34,
                bold=True,
                color=(0.34, 0.20, 0.10, 1),
                size_hint=(None, None),
                size=(cell * 1.8, cell * 0.62),
                pos=(
                    cx - cell * 0.9,
                    river_y - cell * 0.31
                ),
                halign="center",
                valign="middle",
            )

            label.text_size = label.size
            self.add_widget(label)
            self.labels.append(label)

        # ==========================================
        # Draw chess pieces
        # ==========================================
        for r in range(10):
            for c in range(9):
                p = self.game.board[r][c]

                if p == ".":
                    continue

                px, py = self.center(r, c)
                red = side_of(p) == "red"

                label = Label(
                    text=PIECE_NAMES[p],
                    font_name=self.font,
                    bold=True,
                    font_size=cell * 0.51,
                    color=(0.72, 0.04, 0.03, 1)
                          if red else (0.08, 0.08, 0.08, 1),
                    size_hint=(None, None),
                    size=(cell * 0.82, cell * 0.82),
                    pos=(px - cell * 0.41, py - cell * 0.41),
                    halign="center",
                    valign="middle",
                )

                label.text_size = label.size
                self.add_widget(label)
                self.labels.append(label)
                

    def on_touch_down(self,touch):
        if self.collide_point(*touch.pos):
            sq=self.square_at(*touch.pos)
            if sq is not None:
                self.on_square_tap(sq); return True
        return super().on_touch_down(touch)
