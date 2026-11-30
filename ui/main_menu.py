from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label

from ui.fonts import CHINESE_FONT


class MainMenu(BoxLayout):

    def __init__(self, on_single_player, on_multiplayer, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint=(1, 1),
            **kwargs
        )

        content = BoxLayout(
            orientation="vertical",
            size_hint=(0.75, None),
            height=dp(350),
            spacing=dp(20)
        )

        self.add_widget(Label(
            text="象棋\nXIANGQI",
            font_name=CHINESE_FONT,
            font_size="32sp",
            bold=True,
            halign="center"
        ))

        # content.add_widget(Label(
        #     text="象棋\nXIANGQI",
        #     font_size="32sp",
        #     bold=True,
        #     size_hint_y=None,
        #     height=dp(110)
        # ))

        content.add_widget(Label(
            text="Choose your game mode",
            font_size="18sp",
            size_hint_y=None,
            height=dp(45)
        ))

        single_button = Button(
            text="SINGLE PLAYER",
            font_size="20sp",
            bold=True,
            size_hint_y=None,
            height=dp(65)
        )
        single_button.bind(
            on_release=lambda *_: on_single_player()
        )

        multiplayer_button = Button(
            text="MULTIPLAYER",
            font_size="20sp",
            bold=True,
            size_hint_y=None,
            height=dp(65)
        )
        multiplayer_button.bind(
            on_release=lambda *_: on_multiplayer()
        )

        content.add_widget(single_button)
        content.add_widget(multiplayer_button)

        center = AnchorLayout(
            anchor_x="center",
            anchor_y="center"
        )
        center.add_widget(content)

        self.add_widget(center)