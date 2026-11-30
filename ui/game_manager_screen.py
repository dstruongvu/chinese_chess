
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView


class GameManagerScreen(BoxLayout):
    def __init__(
        self,
        mode="single",
        games=None,
        on_new_game=None,
        on_reconnect=None,
        on_delete=None,
        on_back=None,
        **kwargs
    ):
        super().__init__(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(12),
            **kwargs
        )

        self.mode = mode
        self.games = games or []
        self.on_new_game = on_new_game
        self.on_reconnect = on_reconnect
        self.on_delete = on_delete
        self.on_back = on_back

        mode_title = (
            "SINGLE PLAYER"
            if mode == "single"
            else "MULTIPLAYER"
        )

        self.add_widget(Label(
            text=mode_title,
            font_size="26sp",
            bold=True,
            size_hint_y=None,
            height=dp(55)
        ))

        self.add_widget(Label(
            text="Saved Games",
            font_size="20sp",
            bold=True,
            size_hint_y=None,
            height=dp(40)
        ))

        self.scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=False
        )

        self.games_container = GridLayout(
            cols=1,
            spacing=dp(10),
            size_hint_y=None
        )
        self.games_container.bind(
            minimum_height=self.games_container.setter(
                "height"
            )
        )

        self.scroll.add_widget(self.games_container)
        self.add_widget(self.scroll)

        self.refresh_games()

        new_game_button = Button(
            text="NEW GAME",
            font_size="20sp",
            bold=True,
            size_hint_y=None,
            height=dp(65)
        )
        new_game_button.bind(
            on_release=lambda *_: (
                self.on_new_game()
                if self.on_new_game else None
            )
        )
        self.add_widget(new_game_button)

        back_button = Button(
            text="BACK TO MENU",
            size_hint_y=None,
            height=dp(50)
        )
        back_button.bind(
            on_release=lambda *_: (
                self.on_back()
                if self.on_back else None
            )
        )
        self.add_widget(back_button)

    def refresh_games(self):
        self.games_container.clear_widgets()

        if not self.games:
            self.games_container.add_widget(Label(
                text="No saved games yet.",
                font_size="16sp",
                size_hint_y=None,
                height=dp(70)
            ))
            return

        for game in self.games:
            game_id = game["game_id"]
            game_mode = game["game_mode"]
            last_played = game.get("last_played", "")

            display_time = (
                last_played[:19].replace("T", " ")
                if last_played else "Unknown"
            )

            game_button = Button(
                text=(
                    f"{game_mode.upper()} GAME\n"
                    f"ID: {game_id[:16]}...\n"
                    f"Last played: {display_time}"
                ),
                font_size="14sp",
                size_hint_y=None,
                height=dp(100)
            )

            game_button.bind(
                on_release=lambda _, selected=game:
                    self.show_game_actions(selected)
            )

            self.games_container.add_widget(game_button)

    def show_game_actions(self, game):
        popup_content = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            padding=dp(12)
        )

        popup = Popup(
            title="Saved Game",
            content=popup_content,
            size_hint=(0.85, None),
            height=dp(260)
        )

        reconnect_button = Button(
            text="RECONNECT TO GAME",
            size_hint_y=None,
            height=dp(50)
        )

        delete_button = Button(
            text="DELETE GAME",
            size_hint_y=None,
            height=dp(50)
        )

        cancel_button = Button(
            text="CANCEL",
            size_hint_y=None,
            height=dp(45)
        )

        def reconnect(*_):
            popup.dismiss()
            if self.on_reconnect:
                self.on_reconnect(game["game_id"])

        def delete(*_):
            popup.dismiss()
            self.confirm_delete(game)

        reconnect_button.bind(on_release=reconnect)
        delete_button.bind(on_release=delete)
        cancel_button.bind(on_release=popup.dismiss)

        popup_content.add_widget(reconnect_button)
        popup_content.add_widget(delete_button)
        popup_content.add_widget(cancel_button)

        popup.open()

    def confirm_delete(self, game):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(12),
            padding=dp(12)
        )

        content.add_widget(Label(
            text="Delete this saved game?\nThis cannot be undone."
        ))

        popup = Popup(
            title="Confirm Delete",
            content=content,
            size_hint=(0.85, None),
            height=dp(220)
        )

        buttons = BoxLayout(
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )

        delete_button = Button(text="DELETE")
        cancel_button = Button(text="CANCEL")

        def do_delete(*_):
            popup.dismiss()
            if self.on_delete:
                self.on_delete(game["game_id"])

        delete_button.bind(on_release=do_delete)
        cancel_button.bind(on_release=popup.dismiss)

        buttons.add_widget(delete_button)
        buttons.add_widget(cancel_button)
        content.add_widget(buttons)

        popup.open()
