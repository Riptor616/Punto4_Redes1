# app_kivy.py
from kivy.app import App
from kivy.lang import Builder
from kivy.clock import Clock
from kivy.properties import StringProperty, BooleanProperty
import requests
import threading
import time
import random
import json

KV = """
BoxLayout:
    orientation: "vertical"
    padding: 12
    spacing: 10

    Label:
        text: "Rastreador mínimo (consentido)"
        size_hint_y: None
        height: "40dp"

    TextInput:
        id: phone
        hint_text: "Número telefónico (ej +57300...)"
        multiline: False
        size_hint_y: None
        height: "40dp"

    BoxLayout:
        size_hint_y: None
        height: "40dp"
        spacing: 8
        Button:
            text: "Pedir código"
            on_release: root.request_code(phone.text)
        Button:
            text: "Verificar"
            on_release: root.open_verify(phone.text)

    Label:
        id: status
        text: root.status_text
        size_hint_y: None
        height: "40dp"

    BoxLayout:
        size_hint_y: None
        height: "40dp"
        spacing: 8
        Button:
            id: start_btn
            text: "Iniciar envío"
            on_release: root.start_sending()
            disabled: not root.can_send
        Button:
            id: stop_btn
            text: "Detener envío"
            on_release: root.stop_sending()
            disabled: not root.sending

    Label:
        text: "Servidor:"
        size_hint_y: None
        height: "24dp"
    TextInput:
        id: server
        text: root.server_url
        multiline: False
        size_hint_y: None
        height: "40dp"

    Label:
        text: "Nota: en Android requiere permisos de ubicación. Este prototipo simula GPS en escritorio."
        font_size: "12sp"
"""

class TrackerApp(App):
    status_text = StringProperty("Sin verificar")
    server_url = StringProperty("http://YOUR_SERVER_IP:5000")  # <- cambiar por IP del servidor
    token = None
    phone = None
    sending = BooleanProperty(False)
    can_send = BooleanProperty(False)

    def build(self):
        self.root = Builder.load_string(KV)
        return self.root

    def request_code(self, phone):
        if not phone:
            self.status_text = "Ingrese número."
            return
        self.phone = phone
        url = f"{self.server_url}/api/request_code"
        try:
            r = requests.post(url, json={'phone': phone}, timeout=6)
            if r.ok:
                j = r.json()
                code = j.get('code')
                # en el prototipo mostramos el código (porque es simulado)
                self.status_text = f"Código enviado (simulado): {code}"
            else:
                self.status_text = f"Error: {r.text}"
        except Exception as e:
            self.status_text = f"Error conexión: {e}"

    def open_verify(self, phone):
        if not phone:
            self.status_text = "Ingrese número."
            return
        from kivy.uix.popup import Popup
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.textinput import TextInput
        from kivy.uix.button import Button
        layout = BoxLayout(orientation='vertical', spacing=6, padding=6)
        ti = TextInput(hint_text='Código', multiline=False)
        btn = Button(text='Enviar')
        layout.add_widget(ti)
        layout.add_widget(btn)
        popup = Popup(title='Ingrese código', content=layout, size_hint=(.8,.4))
        def do_verify(instance):
            code = ti.text.strip()
            popup.dismiss()
            threading.Thread(target=self.verify_code, args=(phone, code)).start()
        btn.bind(on_release=do_verify)
        popup.open()

    def verify_code(self, phone, code):
        url = f"{self.server_url}/api/verify_code"
        try:
            r = requests.post(url, json={'phone': phone, 'code': code}, timeout=6)
            if r.ok:
                j = r.json()
                self.token = j.get('token')
                self.phone = phone
                self.status_text = "Verificado. Token obtenido."
                self.can_send = True
            else:
                self.status_text = f"Verificación falló: {r.text}"
        except Exception as e:
            self.status_text = f"Error conexión: {e}"

    def start_sending(self):
        if not self.token or not self.phone:
            self.status_text = "Verifique número primero."
            return
        self.sending = True
        self.status_text = "Enviando ubicación..."
        # enviamos inmediatamente y luego cada X segundos
        self._event = Clock.schedule_interval(lambda dt: threading.Thread(target=self.send_location).start(), 600)  # 600s = 10 minutos
        # enviar ahora
        threading.Thread(target=self.send_location).start()

    def stop_sending(self):
        if hasattr(self, '_event'):
            self._event.cancel()
        self.sending = False
        self.status_text = "Envio detenido."

    def send_location(self):
        # En Android con Plyer podemos obtener GPS; aquí hacemos un intento, y si no disponible simulamos.
        lat, lon, acc = None, None, None
        try:
            from plyer import gps
            # plyer requiere callback setup en Android; para este prototipo simple usaremos simulación
            # Si deseas integrar GPS real, registra callbacks y usa gps.configure(), gps.start()
            raise Exception("Modo demo: no se usa GPS de Plyer en este prototipo.")
        except Exception:
            # simulación: coordenadas aleatorias cerca de un punto (ej Bogotá)
            lat = 4.64993 + random.uniform(-0.01, 0.01)
            lon = -74.062 + random.uniform(-0.01, 0.01)
            acc = 10.0

        payload = {
            'phone': self.phone,
            'token': self.token,
            'lat': lat,
            'lon': lon,
            'accuracy': acc
        }
        try:
            r = requests.post(f"{self.server_url}/api/send_location", json=payload, timeout=8)
            if r.ok:
                self.status_text = f"Ubicación enviada: {lat:.5f}, {lon:.5f}"
            else:
                self.status_text = f"Fallo al enviar: {r.text}"
        except Exception as e:
            self.status_text = f"Error envío: {e}"
