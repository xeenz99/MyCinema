"""Bound the destination of authenticated HTTPS requests before each connection."""
import urllib.parse
import urllib.request


class DestinazioneNonConsentita(RuntimeError):
    def __init__(self):
        # Do not expose a URL that may contain a token or API key.
        super().__init__("Destinazione API non autorizzata")


def host_https(url):
    if not isinstance(url, str) or any(ord(c) < 33 or ord(c) == 127 or c == "\\" for c in url):
        return None
    try:
        u = urllib.parse.urlsplit(url)
        if (u.scheme == "https" and u.hostname and u.port in (None, 443)
                and u.username is None and u.password is None):
            return u.hostname.lower()
    except (ValueError, TypeError):
        pass
    return None


class _RedirectAPI(urllib.request.HTTPRedirectHandler):
    def __init__(self, host, consenti_redirect=True):
        self.host = host
        self.consenti_redirect = consenti_redirect

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A second provider host must be selected by an explicit, validated API response,
        # never by an automatic redirect carrying the current credentials.
        if not self.consenti_redirect or host_https(newurl) != self.host:
            if fp is not None:
                fp.close()
            raise DestinazioneNonConsentita()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def apri_api(req, hosts, timeout, *, consenti_redirect=True):
    host = host_https(req.full_url)
    if host is None or host not in hosts:
        raise DestinazioneNonConsentita()
    return urllib.request.build_opener(_RedirectAPI(host, consenti_redirect)).open(req, timeout=timeout)
