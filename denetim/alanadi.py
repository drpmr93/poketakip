"""Alan adı boşta mı? Herkese açık kayıtlardan (.com: RDAP, .tr: whois) sorar."""
import json, socket, sys, urllib.error, urllib.request
for n in sys.argv[1:]:
    try:
        d = json.load(urllib.request.urlopen(f"https://rdap.verisign.com/com/v1/domain/{n}.com", timeout=20))
        print("SONUC", n + ".com", "DOLU", {e["eventAction"]: e["eventDate"][:10] for e in d.get("events", [])}, [x["ldhName"] for x in d.get("nameservers", [])][:2])
    except urllib.error.HTTPError as e: print("SONUC", n + ".com", "BOSTA" if e.code == 404 else e)
    except Exception as e: print("SONUC", n + ".com", repr(e))
    for z in (".com.tr", ".tr"):
        try:
            s = socket.create_connection(("whois.trabis.gov.tr", 43), 20); s.sendall((n + z + "\r\n").encode()); b = b""
            while x := s.recv(4096): b += x
            print("SONUC", n + z, " / ".join(l.strip() for l in b.decode("utf-8", "replace").splitlines() if l.strip())[:350])
        except Exception as e: print("SONUC", n + z, repr(e))
