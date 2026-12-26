import imaplib
from getpass import getpass

address = input("Yahoo address: ")
password = getpass("Password: ")

with imaplib.IMAP4_SSL("imap.mail.yahoo.com", 993) as mail:
    mail.login(address, password)
    status, data = mail.select("INBOX", readonly=True)
    print(status, "message in inbox:", data[0].decode())
