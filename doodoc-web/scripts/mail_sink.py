"""A throwaway SMTP server for local development: accepts any message on 127.0.0.1:1025 and prints it.
Lets you see the confirmation, reminder and sign-in emails without sending real mail. Never use it outside your machine.
    python scripts/mail_sink.py
"""
import socketserver


class Handler(socketserver.StreamRequestHandler):
    def reply(self, text):
        self.wfile.write(text.encode() + b"\r\n")

    def handle(self):
        self.reply("220 mail-sink ready")
        lines, in_data = [], False
        for raw in self.rfile:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if in_data:
                if line == ".":
                    in_data = False
                    print("\n" + "=" * 70 + "\n" + "\n".join(lines) + "\n" + "=" * 70, flush=True)
                    lines = []
                    self.reply("250 queued")
                else:
                    lines.append(line[1:] if line.startswith("..") else line)
                continue
            cmd = line.upper()
            if cmd.startswith(("EHLO", "HELO")):
                self.reply("250 mail-sink")
            elif cmd.startswith(("MAIL", "RCPT", "RSET", "NOOP")):
                self.reply("250 ok")
            elif cmd.startswith("DATA"):
                in_data = True
                self.reply("354 end with .")
            elif cmd.startswith("QUIT"):
                self.reply("221 bye")
                return
            else:
                self.reply("502 not supported")


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", 1025), Handler) as srv:
        print("mail sink listening on 127.0.0.1:1025 (Ctrl+C to stop)", flush=True)
        srv.serve_forever()
