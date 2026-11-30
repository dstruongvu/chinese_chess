
import secrets

from kivy.core.clipboard import Clipboard
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput


class MultiplayerLobby(BoxLayout):

    def __init__(
        self,
        on_join_room=None,
        on_leave_room=None,
        on_back=None,
        **kwargs
    ):
        super().__init__(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(12),
            **kwargs
        )

        self.on_join_room = on_join_room
        self.on_leave_room = on_leave_room
        self.on_back = on_back

        title = Label(
            text="MULTIPLAYER",
            font_size="26sp",
            bold=True,
            size_hint_y=None,
            height=dp(55)
        )
        self.add_widget(title)

        self.status = Label(
            text="Starting network...",
            font_size="16sp",
            size_hint_y=None,
            height=dp(45)
        )
        self.add_widget(self.status)

        self.peer_status = Label(
            text="Connected opponents: 0",
            font_size="15sp",
            size_hint_y=None,
            height=dp(35)
        )
        self.add_widget(self.peer_status)

        self.add_widget(Label(
            text="Room ID",
            size_hint_y=None,
            height=dp(30),
            halign="left"
        ))

        self.room_id_input = TextInput(
            hint_text="Enter room ID",
            multiline=False,
            font_size="18sp",
            size_hint_y=None,
            height=dp(50)
        )
        self.add_widget(self.room_id_input)

        room_buttons = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(50),
            spacing=dp(8)
        )

        generate_button = Button(
            text="GENERATE ROOM ID"
        )
        generate_button.bind(
            on_release=lambda *_: self.generate_room_id()
        )

        copy_button = Button(
            text="COPY"
        )
        copy_button.bind(
            on_release=lambda *_: self.copy_room_id()
        )

        room_buttons.add_widget(generate_button)
        room_buttons.add_widget(copy_button)
        self.add_widget(room_buttons)

        self.add_widget(Label(
            text="Shared password",
            size_hint_y=None,
            height=dp(30),
            halign="left"
        ))

        self.password_input = TextInput(
            hint_text="Enter shared password",
            password=True,
            multiline=False,
            font_size="18sp",
            size_hint_y=None,
            height=dp(50)
        )
        self.add_widget(self.password_input)

        join_button = Button(
            text="JOIN ROOM",
            bold=True,
            font_size="18sp",
            size_hint_y=None,
            height=dp(55)
        )
        join_button.bind(
            on_release=lambda *_: self.join_room()
        )
        self.add_widget(join_button)

        leave_button = Button(
            text="LEAVE ROOM",
            size_hint_y=None,
            height=dp(50)
        )
        leave_button.bind(
            on_release=lambda *_: self.leave_room()
        )
        self.add_widget(leave_button)

        back_button = Button(
            text="BACK TO MENU",
            size_hint_y=None,
            height=dp(50)
        )
        back_button.bind(
            on_release=lambda *_: self.go_back()
        )
        self.add_widget(back_button)

    def generate_room_id(self):
        chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

        room_id = "".join(
            secrets.choice(chars)
            for _ in range(10)
        )

        self.room_id_input.text = room_id
        self.set_status("Room ID generated.")

    def copy_room_id(self):
        room_id = self.room_id_input.text.strip()

        if not room_id:
            self.set_status("Generate a room ID first.")
            return

        Clipboard.copy(room_id)
        self.set_status("Room ID copied.")

    def join_room(self):
        room_id = self.room_id_input.text.strip()
        password = self.password_input.text

        if not room_id:
            self.set_status("Please enter a room ID.")
            return

        if not password:
            self.set_status("Please enter a password.")
            return

        self.set_status("Connecting to room...")

        if self.on_join_room:
            self.on_join_room(room_id, password)

    def leave_room(self):
        if self.on_leave_room:
            self.on_leave_room()

    def go_back(self):
        if self.on_back:
            self.on_back()

    def set_status(self, message):
        self.status.text = message

    def set_peer_count(self, count):
        self.peer_status.text = (
            f"Connected opponents: {count}"
        )
