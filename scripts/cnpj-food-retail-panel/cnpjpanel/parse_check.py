"""A recorded PROPFIND answer from the Receita share (Dec 2026, trimmed), used to test the parser offline."""
from .layout import WEBDAV_ROOT
from .rfb import MONTH_RE, parse_propfind

ROOT_XML = """<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:"><d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/</d:href>
<d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
<d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/2023-05/</d:href><d:propstat><d:prop>
<d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
<d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/2026-12/</d:href><d:propstat><d:prop>
<d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
<d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/cnpj.tar.gz</d:href><d:propstat><d:prop>
<d:getcontentlength>123</d:getcontentlength><d:resourcetype/></d:prop></d:propstat></d:response></d:multistatus>"""

MONTH_XML = """<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:"><d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/2026-09/</d:href>
<d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
<d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/2026-09/Estabelecimentos0.zip</d:href><d:propstat><d:prop>
<d:getcontentlength>2243400000</d:getcontentlength><d:getlastmodified>Mon, 14 Sep 2026 15:02:59 GMT</d:getlastmodified>
<d:resourcetype/></d:prop></d:propstat></d:response>
<d:response><d:href>/public.php/dav/files/YggdBLfdninEJX9/2026-09/Municipios.zip</d:href><d:propstat><d:prop>
<d:getcontentlength>1500</d:getcontentlength><d:resourcetype/></d:prop></d:propstat></d:response></d:multistatus>"""


def parse_propfind_example():
    items = parse_propfind(ROOT_XML, WEBDAV_ROOT + "/")
    months = sorted(i["name"] for i in items if i["is_dir"] and MONTH_RE.match(i["name"]))
    files = {i["name"]: i["size"] for i in parse_propfind(MONTH_XML, f"{WEBDAV_ROOT}/2026-09/") if not i["is_dir"]}
    return months, files
