import imaplib
import os

address = os.environ["YAHOO_ADDRESS"]
password = os.environ["YAHOO_APP_PASSWORD"]

with imaplib.IMAP4_SSL("imap.mail.yahoo.com", 993) as mail:
    mail.login(address, password)
    status, data = mail.select("INBOX", readonly=True)
    print(status, "messages in inbox:", data[0].decode())