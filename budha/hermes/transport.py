"""The gateway WebSocket, over libsoup (ADR 0003).

The Hermes client talks to a transport through four calls: open, send, close,
and the three callbacks given to open. Tests use a fake with the same shape.
"""

from gi.repository import Gio, GLib, Soup

# Transcript pages can be up to 2 MiB (Hermes' session.transcript); leave room.
MAX_INCOMING_BYTES = 8 * 1024 * 1024


class SoupTransport:
    def __init__(self):
        self._session = Soup.Session()
        self._cancellable = Gio.Cancellable()
        self._connection = None

    def open(self, grant, on_open, on_message, on_closed) -> None:
        message = Soup.Message.new("GET", grant.ws_url)

        def connected(session, result, *_):
            try:
                connection = session.websocket_connect_finish(result)
            except GLib.Error as error:
                on_closed(error.message)
                return
            # The contract asks clients to check the server chose the gateway
            # protocol, not just that the upgrade succeeded.
            if connection.get_protocol() != grant.ws_protocol:
                connection.close(Soup.WebsocketCloseCode.PROTOCOL_ERROR, None)
                on_closed(f"the gateway did not select {grant.ws_protocol}")
                return
            connection.set_max_incoming_payload_size(MAX_INCOMING_BYTES)
            connection.connect("message", self._message, on_message)
            connection.connect(
                "closed", lambda conn: on_closed(f"closed ({conn.get_close_code()})")
            )
            self._connection = connection
            on_open()

        # No Origin header: the gateway refuses browser-style connections.
        self._session.websocket_connect_async(
            message,
            None,
            list(grant.protocols),
            GLib.PRIORITY_DEFAULT,
            self._cancellable,
            connected,
        )

    def send(self, text: str) -> None:
        if self._connection is not None:
            self._connection.send_text(text)

    def close(self) -> None:
        self._cancellable.cancel()
        connection, self._connection = self._connection, None
        if connection is not None and connection.get_state() == Soup.WebsocketState.OPEN:
            connection.close(Soup.WebsocketCloseCode.NORMAL, None)

    @staticmethod
    def _message(_connection, kind, data, on_message):
        if kind == Soup.WebsocketDataType.TEXT:
            on_message(data.get_data().decode())
