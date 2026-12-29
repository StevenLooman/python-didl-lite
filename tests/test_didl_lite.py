"""Unit tests for didl_lite."""
# pylint: disable=too-many-lines

from typing import Any

import pytest
from defusedxml import ElementTree as ET

from didl_lite import didl_lite, utils

NAMESPACES = {
    "didl_lite": "urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/",
    "dc": "http://purl.org/dc/elements/1.1/",
    "upnp": "urn:schemas-upnp-org:metadata-1-0/upnp/",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}

ITEM_CLASS = "<upnp:class>object.item</upnp:class>"
TRACK_CLASS = "<upnp:class>object.item.audioItem.musicTrack</upnp:class>"
CONTAINER_CLASS = "<upnp:class>object.container</upnp:class>"
MALFORMED_DESCRIPTORS = ['<desc id="a">x</desc>', '<desc nameSpace="n">x</desc>']


def _didl(content: str) -> str:
    """Wrap content in a DIDL-Lite root element."""
    return (
        '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"'
        ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
        ' xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"'
        ' xmlns:v="urn:vendor">'
        f"{content}</DIDL-Lite>"
    )


def _item(content: str, upnp_class: str = ITEM_CLASS) -> str:
    """Create an item element."""
    return f'<item id="1" parentID="0" restricted="1"><dc:title>T</dc:title>{upnp_class}{content}</item>'


def _container(content: str) -> str:
    """Create a container element."""
    return (
        f'<container id="1" parentID="0" restricted="1"><dc:title>C</dc:title>{CONTAINER_CLASS}{content}</container>'
    )


def _parse_one(xml: str, strict: bool = True) -> Any:
    """Parse a document which should result in exactly one object."""
    objects = didl_lite.from_xml_string(xml, strict)
    assert len(objects) == 1
    return objects[0]


class TestDidlLite:
    """Tests for didl_lite."""

    # pylint: disable=too-many-public-methods

    def test_item_from_xml(self) -> None:
        """Test item from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item id="0" parentID="0" restricted="1">
        <dc:title>Audio Item Title</dc:title>
        <upnp:class>object.item.audioItem</upnp:class>
        <dc:language>English</dc:language>
        <res protocolInfo="protocol_info">url</res>
        <upnp:longDescription>Long description</upnp:longDescription>
    </item>
</DIDL-Lite>"""
        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        item = items[0]
        assert item.xml_el is not None
        assert getattr(item, "title") == "Audio Item Title"
        assert getattr(item, "upnp_class") == "object.item.audioItem"
        assert getattr(item, "language") == "English"
        assert getattr(item, "longDescription") == "Long description"
        assert getattr(item, "long_description") == "Long description"
        assert isinstance(item, didl_lite.AudioItem)
        assert not hasattr(item, "non_existing")

        resources = item.res
        assert len(resources) == 1
        resource = resources[0]
        assert resource.xml_el is not None
        assert resource.protocol_info == "protocol_info"
        assert resource.uri == "url"
        assert not hasattr(item, "non_existing")
        assert item.res == item.resources

    def test_interleaved_resources_and_properties(self) -> None:
        """Only direct DIDL resources belong to the item, in document order."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">
    <item id="1" parentID="0" restricted="1">
        <dc:title>Track</dc:title>
        <res protocolInfo="http-get:*:audio/flac:*">original</res>
        <upnp:artist role="Performer">Band</upnp:artist>
        <desc id="1" nameSpace="ns"><res>nested</res></desc>
        <res xmlns="urn:vendor">extension</res>
        <res protocolInfo="http-get:*:audio/mpeg:*">alternative</res>
        <upnp:class>object.item.audioItem.musicTrack</upnp:class>
    </item>
</DIDL-Lite>"""
        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1
        track = items[0]
        assert isinstance(track, didl_lite.MusicTrack)
        assert track.title == "Track"
        assert track.artist_role == "Performer"
        assert [resource.uri for resource in track.res] == ["original", "alternative"]
        assert track.descriptors[0].id == "1"

    def test_item_bad_class(self) -> None:
        """Test item from XML that has a badly-cased upnp:class."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item id="0" parentID="0" restricted="1">
        <dc:title>Audio Item Title</dc:title>
        <upnp:class>Object.Item.AudioItem</upnp:class>
        <dc:language>English</dc:language>
        <res protocolInfo="protocol_info">url</res>
        <upnp:longDescription>Long description</upnp:longDescription>
    </item>
</DIDL-Lite>"""
        with pytest.raises(
            didl_lite.DidlLiteException,
            match="upnp:class Object.Item.AudioItem is unknown",
        ):
            didl_lite.from_xml_string(didl_string)

        items = didl_lite.from_xml_string(didl_string, strict=False)
        assert len(items) == 1

        item = items[0]
        assert isinstance(item, didl_lite.AudioItem)

    def test_item_from_xml_not_strict(self) -> None:
        """Test item from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item id="0" parentID="0" restricted="1">
        <dc:title>Audio Item Title</dc:title>
        <upnp:class>object.item.audioItem</upnp:class>
        <dc:language>English</dc:language>
        <res>url</res>
    </item>
</DIDL-Lite>"""
        items = didl_lite.from_xml_string(didl_string, strict=False)
        assert len(items) == 1

        item = items[0]
        assert item.xml_el is not None
        assert getattr(item, "title") == "Audio Item Title"
        assert getattr(item, "upnp_class") == "object.item.audioItem"
        assert getattr(item, "language") == "English"
        assert isinstance(item, didl_lite.AudioItem)
        assert not hasattr(item, "non_existing")

        resources = item.res
        assert len(resources) == 1
        resource = resources[0]
        assert resource.xml_el is not None
        assert resource.protocol_info is None  # This is now allowed with strict=False
        assert resource.uri == "url"
        assert not hasattr(item, "non_existing")
        assert item.res == item.resources

    def test_item_to_xml(self) -> None:
        """Test item to XML."""
        resource = didl_lite.Resource("url", "protocol_info")
        items = [
            didl_lite.AudioItem(
                id="0",
                parent_id="0",
                title="Audio Item Title",
                restricted="1",
                resources=[resource],
                language="English",
                longDescription="Long description",
            ),
        ]
        didl_string = didl_lite.to_xml_string(*items).decode("utf-8")

        assert 'xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"' in didl_string
        assert 'xmlns:dc="http://purl.org/dc/elements/1.1/"' in didl_string
        assert 'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"' in didl_string
        assert 'xmlns:sec="http://www.sec.co.kr/"' in didl_string
        assert 'xmlns:ns1="urn:schemas-upnp-org:metadata-1-0/upnp/"' not in didl_string

        didl_el = ET.fromstring(didl_string)

        item_el = didl_el.find("./didl_lite:item", NAMESPACES)
        assert item_el is not None
        assert item_el.attrib["id"] == "0"
        assert item_el.attrib["parentID"] == "0"
        assert item_el.attrib["restricted"] == "1"

        title_el = item_el.find("./dc:title", NAMESPACES)
        assert title_el is not None
        assert title_el.text == "Audio Item Title"

        class_el = item_el.find("./upnp:class", NAMESPACES)
        assert class_el is not None
        assert class_el.text == "object.item.audioItem"

        language_el = item_el.find("./dc:language", NAMESPACES)
        assert language_el is not None
        assert language_el.text == "English"

        long_description_el = item_el.find("./upnp:longDescription", NAMESPACES)
        assert long_description_el is not None
        assert long_description_el.text == "Long description"

        res_el = item_el.find("./didl_lite:res", NAMESPACES)
        assert res_el is not None
        assert res_el.attrib["protocolInfo"] == "protocol_info"
        assert res_el.text == "url"

    def test_item_repr(self) -> None:
        """Test item's repr can convert back to an equivalent item."""
        # pylint: disable=import-outside-toplevel
        # repr method doesn't know how package was imported, so only uses class names
        from didl_lite.didl_lite import AudioItem, Resource

        item = AudioItem(
            id="0",
            parent_id="0",
            title="Audio Item Title",
            restricted="1",
            res=[
                Resource("url", "protocol_info"),
                Resource("url2", "protocol_info2"),
            ],
            language="English",
        )

        item_repr = repr(item)
        item_remade = eval(item_repr)  # pylint: disable=eval-used
        assert ET.tostring(item.to_xml()) == ET.tostring(item_remade.to_xml())

    @pytest.mark.parametrize(
        "suffix",
        ["videoAlbum", "videoAlbum.videoBroadcastShow", "videoAlbum.videoBroadcastSeason"],
    )
    def test_video_album_from_xml(self, suffix: str) -> None:
        """Keep video albums, shows and seasons when browsing a media server."""
        upnp_class = f"object.container.album.{suffix}"
        didl_string = f"""
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/">
    <container id="12" parentID="4" restricted="1" childCount="3">
        <dc:title>Example</dc:title>
        <upnp:genre>Drama</upnp:genre>
        <upnp:longDescription>Plot</upnp:longDescription>
        <upnp:seriesTitle>Example series</upnp:seriesTitle>
        <upnp:albumArtURI>http://example.com/poster.jpg</upnp:albumArtURI>
        <upnp:class>{upnp_class}</upnp:class>
    </container>
</DIDL-Lite>
"""
        items = didl_lite.from_xml_string(didl_string, strict=False)
        assert len(items) == 1
        album = items[0]
        assert isinstance(album, didl_lite.Album)
        assert album.upnp_class == upnp_class
        assert album.id == "12"
        assert album.title == "Example"
        assert album.child_count == "3"
        assert album.genre == "Drama"
        assert album.long_description == "Plot"
        assert album.series_title == "Example series"
        assert album.album_art_uri == "http://example.com/poster.jpg"
        assert album.actor is None

        album_el = album.to_xml()
        assert album_el.findtext("upnp:genre") == "Drama"
        assert album_el.findtext("upnp:longDescription") == "Plot"
        assert album_el.findtext("upnp:seriesTitle") == "Example series"
        assert album_el.findtext("upnp:albumArtURI") == "http://example.com/poster.jpg"
        assert album_el.find("upnp:actor") is None
        assert album_el.find("dc:longDescription") is None

    def test_album_long_description_namespace(self) -> None:
        """Test album keeps longDescription in the upnp namespace."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/">
    <container id="1" parentID="0" restricted="1">
        <dc:title>Album Title</dc:title>
        <upnp:class>object.container.album</upnp:class>
        <upnp:longDescription>Plot</upnp:longDescription>
    </container>
</DIDL-Lite>"""
        album = didl_lite.from_xml_string(didl_string)[0]
        assert isinstance(album, didl_lite.Album)
        assert album.long_description == "Plot"

        didl_el = ET.fromstring(didl_lite.to_xml_string(album))
        album_el = didl_el.find("./didl_lite:container", NAMESPACES)
        assert album_el is not None
        assert album_el.findtext("./upnp:longDescription", namespaces=NAMESPACES) == "Plot"
        assert album_el.find("./dc:longDescription", NAMESPACES) is None

    def test_redefined_property_written_once(self) -> None:
        """Test a property redefined by a subclass is written once, as the subclass defines it."""

        class CustomAlbum(didl_lite.Album):
            """Album redefining properties of its parent."""

            upnp_class = "object.container.album.customAlbum"
            didl_properties_defs = didl_lite.Album.didl_properties_defs + [
                ("upnp", "longDescription", "O"),
                ("upnp", "rights", "O"),
            ]

        album = CustomAlbum(
            id="1", parent_id="0", title="Album Title", restricted="1", long_description="Plot", rights="Rights"
        )

        didl_el = ET.fromstring(didl_lite.to_xml_string(album))
        album_el = didl_el.find("./didl_lite:container", NAMESPACES)
        assert album_el is not None
        assert [el.text for el in album_el.findall("./upnp:longDescription", NAMESPACES)] == ["Plot"]
        assert [el.text for el in album_el.findall("./upnp:rights", NAMESPACES)] == ["Rights"]
        assert album_el.find("./dc:rights", NAMESPACES) is None

    def test_container_from_xml(self) -> None:
        """Test container from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <container id="0" parentID="0" restricted="1">
        <dc:title>Album Container Title</dc:title>
        <upnp:class>object.container.album</upnp:class>

        <item id="1" parentID="0" restricted="1">
            <dc:title>Audio Item Title</dc:title>
            <upnp:class>object.item.audioItem</upnp:class>
            <dc:language>English</dc:language>
            <res protocolInfo="protocol_info">url</res>
        </item>
    </container>
</DIDL-Lite>"""
        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        container = items[0]
        assert container.xml_el is not None
        assert isinstance(container, didl_lite.Container)
        assert getattr(container, "title") == "Album Container Title"
        assert getattr(container, "upnp_class") == "object.container.album"

        item = container[0]
        assert item.xml_el is not None
        assert item.title == "Audio Item Title"
        assert item.upnp_class == "object.item.audioItem"
        assert item.language == "English"

        resources = item.res
        assert len(resources) == 1
        resource = resources[0]
        assert resource.xml_el is not None
        assert resource.protocol_info == "protocol_info"
        assert resource.uri == "url"
        assert item.res == item.resources

    def test_container_to_xml(self) -> None:
        """Test container to XML."""
        container = didl_lite.Album(id="0", parent_id="0", title="Audio Item Title", restricted="1")
        resource = didl_lite.Resource("url", "protocol_info")
        item = didl_lite.AudioItem(
            id="0",
            parent_id="0",
            title="Audio Item Title",
            restricted="1",
            resources=[resource],
            language="English",
        )
        container.append(item)

        didl_string = didl_lite.to_xml_string(container).decode("utf-8")
        didl_el = ET.fromstring(didl_string)

        container_el = didl_el.find("./didl_lite:container", NAMESPACES)
        assert container_el is not None
        assert container_el.attrib["id"] == "0"
        assert container_el.attrib["parentID"] == "0"
        assert container_el.attrib["restricted"] == "1"

        item_el = container_el.find("./didl_lite:item", NAMESPACES)
        assert item_el is not None
        assert item_el.attrib["id"] == "0"
        assert item_el.attrib["parentID"] == "0"
        assert item_el.attrib["restricted"] == "1"

        title_el = item_el.find("./dc:title", NAMESPACES)
        assert title_el is not None
        assert title_el.text == "Audio Item Title"

        class_el = item_el.find("./upnp:class", NAMESPACES)
        assert class_el is not None
        assert class_el.text == "object.item.audioItem"

        language_el = item_el.find("./dc:language", NAMESPACES)
        assert language_el is not None
        assert language_el.text == "English"

        res_el = item_el.find("./didl_lite:res", NAMESPACES)
        assert res_el is not None
        assert res_el.attrib["protocolInfo"] == "protocol_info"
        assert res_el.text == "url"

    def test_container_repr(self) -> None:
        """Test containers's repr can convert back to an equivalent container."""
        # pylint: disable=import-outside-toplevel
        from didl_lite.didl_lite import Album, AudioItem, Resource

        container = Album(id="0", parent_id="0", title="Audio Item Title", restricted="1")
        resource = Resource("url", "protocol_info")
        item = AudioItem(
            id="0",
            parent_id="0",
            title="Audio Item Title",
            restricted="1",
            resources=[resource],
            language="English",
        )
        container.append(item)

        container_repr = repr(container)
        container_remade = eval(container_repr)  # pylint: disable=eval-used
        assert ET.tostring(container.to_xml()) == ET.tostring(container_remade.to_xml())

    def test_descriptor_from_xml_root(self) -> None:
        """Test root descriptor from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <desc id="1" nameSpace="ns" type="type">Text</desc>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        descriptor = items[0]
        assert descriptor is not None
        assert descriptor.xml_el is not None
        assert getattr(descriptor, "id") == "1"
        assert getattr(descriptor, "name_space") == "ns"
        assert getattr(descriptor, "type") == "type"
        assert getattr(descriptor, "text") == "Text"

    def test_descriptor_from_xml_item(self) -> None:
        """Test item descriptor from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item id="1" parentID="0" restricted="1">
        <dc:title>Audio Item Title</dc:title>
        <upnp:class>object.item.audioItem</upnp:class>
        <dc:language>English</dc:language>
        <res protocolInfo="protocol_info">url</res>
        <desc id="1" nameSpace="ns" type="type">Text</desc>
    </item>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        item = items[0]
        assert item is not None
        assert isinstance(item, didl_lite.AudioItem)

        descriptor = item.descriptors[0]
        assert descriptor is not None
        assert descriptor.xml_el is not None
        assert descriptor.id == "1"
        assert descriptor.name_space == "ns"
        assert descriptor.type == "type"
        assert descriptor.text == "Text"

    def test_descriptor_from_xml_container(self) -> None:
        """Test container descriptor from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <container id="0" parentID="0" restricted="1">
        <dc:title>Album Container Title</dc:title>
        <upnp:class>object.container.album</upnp:class>

        <desc id="1" nameSpace="ns" type="type">Text</desc>
    </container>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        container = items[0]
        assert container is not None
        assert container.xml_el is not None
        assert isinstance(container, didl_lite.Container)

        descriptor = container.descriptors[0]
        assert descriptor is not None
        assert descriptor.xml_el is not None
        assert descriptor.id == "1"
        assert descriptor.name_space == "ns"
        assert descriptor.type == "type"
        assert descriptor.text == "Text"

    def test_descriptor_from_xml_container_item(self) -> None:
        """Test item descriptor in container from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <container id="0" parentID="0" restricted="1">
        <dc:title>Album Container Title</dc:title>
        <upnp:class>object.container.album</upnp:class>

        <item id="1" parentID="0" restricted="1">
            <dc:title>Audio Item Title</dc:title>
            <upnp:class>object.item.audioItem</upnp:class>
            <dc:language>English</dc:language>
            <res protocolInfo="protocol_info">url</res>
            <desc id="1" nameSpace="ns" type="type">Text</desc>
        </item>
    </container>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        container = items[0]
        assert container is not None
        assert isinstance(container, didl_lite.Container)

        item = container[0]
        assert item is not None

        descriptor = item.descriptors[0]
        assert descriptor is not None
        assert descriptor.xml_el is not None
        assert descriptor.id == "1"
        assert descriptor.name_space == "ns"
        assert descriptor.type == "type"
        assert descriptor.text == "Text"

    def test_descriptor_to_xml(self) -> None:
        """Test descriptor to XML."""
        descriptor = didl_lite.Descriptor(id="1", name_space="ns", type="type", text="Text")
        item = didl_lite.AudioItem(
            id="0",
            parent_id="0",
            title="Audio Item Title",
            restricted="1",
            language="English",
            descriptors=[descriptor],
        )
        didl_string = didl_lite.to_xml_string(item).decode("utf-8")
        didl_el = ET.fromstring(didl_string)

        item_el = didl_el.find("./didl_lite:item", NAMESPACES)
        assert item_el is not None

        descriptor_el = item_el.find("./didl_lite:desc", NAMESPACES)
        assert descriptor_el is not None
        assert len(descriptor_el.attrib) == 3
        assert descriptor_el.attrib["id"] == "1"
        assert descriptor_el.attrib["nameSpace"] == "ns"
        assert descriptor_el.attrib["type"] == "type"
        assert descriptor_el.text == "Text"

        descriptor = didl_lite.Descriptor(id="2", name_space="ns2")
        descriptor_el = descriptor.to_xml()
        assert descriptor_el is not None
        assert len(descriptor_el.attrib) == 2
        assert descriptor_el.attrib["id"] == "2"
        assert descriptor_el.attrib["nameSpace"] == "ns2"

    def test_descriptor_repr(self) -> None:
        """Test descriptor's repr can convert back to an equivalent descriptorb."""
        # pylint: disable=import-outside-toplevel
        from didl_lite.didl_lite import Descriptor

        descriptor = Descriptor(id="1", name_space="ns", type="type", text="Text")

        descriptor_repr = repr(descriptor)
        descriptor_remade = eval(descriptor_repr)  # pylint: disable=eval-used
        assert ET.tostring(descriptor.to_xml()) == ET.tostring(descriptor_remade.to_xml())

    def test_item_order(self) -> None:
        """Test item ordering."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item id="0" parentID="0" restricted="1">
        <dc:title>Audio Item Title 1</dc:title>
        <upnp:class>object.item.audioItem</upnp:class>
        <dc:language>English</dc:language>
    </item>
    <container id="1" parentID="0" restricted="1">
        <dc:title>Album Container Title</dc:title>
        <upnp:class>object.container.album</upnp:class>
    </container>
    <item id="2" parentID="0" restricted="1">
        <dc:title>Audio Item Title 1</dc:title>
        <upnp:class>object.item.audioItem</upnp:class>
        <dc:language>English</dc:language>
    </item>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 3

        assert isinstance(items[0], didl_lite.AudioItem)
        assert isinstance(items[1], didl_lite.Album)
        assert isinstance(items[2], didl_lite.AudioItem)

    def test_item_property_attribute_from_xml(self) -> None:
        """Test item property from XML attribute."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item id="0" parentID="0" restricted="1">
        <dc:title>Video Item Title</dc:title>
        <upnp:class>object.item.videoItem</upnp:class>
        <upnp:genre id="genreId">Action</upnp:genre>
    </item>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        item = items[0]
        assert item is not None
        assert getattr(item, "genre") == "Action"
        assert getattr(item, "genre_id") == "genreId"

    def test_item_property_attribute_to_xml(self) -> None:
        """Test item property to XML."""
        item = didl_lite.VideoItem(
            id="0",
            parent_id="0",
            title="Video Item Title",
            restricted="1",
            genre="Action",
            genre_id="genreId",
        )
        didl_string = didl_lite.to_xml_string(item).decode("utf-8")
        didl_el = ET.fromstring(didl_string)

        item_el = didl_el.find("./didl_lite:item", NAMESPACES)
        assert item_el is not None

        genre_el = item_el.find("./upnp:genre", NAMESPACES)
        assert genre_el is not None
        assert genre_el.text == "Action"
        assert genre_el.attrib["id"] == "genreId"

    def test_item_missing_id(self) -> None:
        """Test item missing ID from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item restricted="1">
        <dc:title>Video Item Title</dc:title>
        <upnp:class>object.item</upnp:class>
    </item>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

    def test_item_set_attributes(self) -> None:
        """Test item attribute from XML."""
        didl_string = """
<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
           xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
           xmlns:dc="http://purl.org/dc/elements/1.1/"
           xmlns:sec="http://www.sec.co.kr/">
    <item restricted="1">
        <dc:title>Video Item Title</dc:title>
        <upnp:class>object.item.videoItem</upnp:class>
    </item>
</DIDL-Lite>"""

        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        item = items[0]
        assert getattr(item, "title") == "Video Item Title"
        assert hasattr(item, "rating")
        assert getattr(item, "rating") is None
        assert isinstance(item, didl_lite.VideoItem)
        assert len(item.res) == 0
        assert item.res == item.resources

    def test_extra_properties(self) -> None:
        """Test extra item properties from XML."""
        didl_string = """
        <DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
                   xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
                   xmlns:dc="http://purl.org/dc/elements/1.1/"
                   xmlns:sec="http://www.sec.co.kr/">
            <item restricted="1">
                <dc:title>Video Item Title</dc:title>
                <upnp:class>object.item.videoItem</upnp:class>
                <upnp:albumArtURI>extra_property</upnp:albumArtURI>
            </item>
        </DIDL-Lite>"""
        items = didl_lite.from_xml_string(didl_string)
        assert len(items) == 1

        item = items[0]
        assert hasattr(item, "album_art_uri")
        assert getattr(item, "album_art_uri") == "extra_property"
        assert getattr(item, "albumArtURI") == "extra_property"

    def test_default_properties_set(self) -> None:
        """Test defaults for item properties."""
        item = didl_lite.VideoItem(id="0", parent_id="0", title="Video Item Title", restricted="1")
        assert hasattr(item, "genre_type")  # property is set

    def test_property_case(self) -> None:
        """Test item properties can be accessed using snake_case or camelCase."""
        item = didl_lite.MusicTrack(
            id="0",
            parent_id="0",
            title="Audio Item Title",
            restricted="1",
            language="English",
            originalTrackNumber="1",
            storage_medium="HDD",
        )
        assert hasattr(item, "original_track_number")
        assert hasattr(item, "originalTrackNumber")
        assert item.original_track_number is item.originalTrackNumber
        assert item.original_track_number == "1"

        assert hasattr(item, "storage_medium")
        assert hasattr(item, "storageMedium")
        assert item.storage_medium is item.storageMedium
        assert item.storage_medium == "HDD"

        assert hasattr(item, "long_description")
        assert hasattr(item, "longDescription")
        assert item.long_description is item.longDescription
        assert item.long_description is None

        assert not hasattr(item, "otherItem")
        assert not hasattr(item, "other_item")

        item.storageMedium = "CD"
        assert item.storage_medium is item.storageMedium
        assert item.storage_medium == "CD"

        item.long_description = "Long description"
        assert item.long_description is item.longDescription
        assert item.long_description == "Long description"

        item.otherItem = "otherItem"
        assert hasattr(item, "otherItem")
        assert not hasattr(item, "other_item")
        assert item.otherItem == "otherItem"

    def test_item_improper_class_nesting(self) -> None:
        """
        Test item from XML that has upnp_class element above item.

        Cater for WiiM Pro and possibly other Linkplay devices that
        emit upnp_class above the item element instead of inside it
        """
        didl_string = """
<DIDL-Lite xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"
    xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/">
    <upnp:class>object.item.audioItem.musicTrack</upnp:class>
    <item id="0">
        <res protocolInfo="protocol_info"></res>
        <dc:title>Music Track Title</dc:title>
        <dc:creator>Music Track Creator</dc:creator>
        <upnp:artist>Artist</upnp:artist>
        <upnp:album>Album</upnp:album>
    </item>
</DIDL-Lite>"""
        items = didl_lite.from_xml_string(didl_string, strict=False)
        assert len(items) == 1

        item = items[0]
        assert isinstance(item, didl_lite.MusicTrack)

    def test_from_xml_string_unbound_prefix(self) -> None:
        """Test from_xml_string with unbound namespace prefix."""
        # The key fix is adding: xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"
        broken_xml = (
            '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/" '
            'xmlns:dlna="urn:schemas-dlna-org:metadata-1-0/">'
            '<item id="1" parentID="0" restricted="1">'
            "<dc:title>Test Title</dc:title>"
            "<song:subTitle>Test Subtitle</song:subTitle>"
            "<upnp:class>object.item.audioItem.musicTrack</upnp:class>"
            "</item>"
            "</DIDL-Lite>"
        )

        # This call should not throw ParseError when strict=False.
        objs = didl_lite.from_xml_string(broken_xml, strict=False)

        assert len(objs) == 1
        assert objs[0].title == "Test Title"
        # Check that the temporary namespace is correctly assigned.
        assert "sub_title" in objs[0].__dict__
        assert objs[0].sub_title == "Test Subtitle"
        assert isinstance(objs[0], didl_lite.MusicTrack)

    def test_from_xml_string_unbound_prefix_without_dlna_namespace(self) -> None:
        """Test unbound prefix recovery when xmlns:dlna is absent.

        Regression: the previous implementation anchored the namespace
        injection on an existing `xmlns:dlna` declaration. Devices such as
        JBL Authentics and WiiM/LinkPlay players emit `<song:*>` tags
        without declaring `xmlns:dlna`, leaving the unbound prefix in place
        and breaking parsing even with strict=False.
        """
        broken_xml = (
            '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
            '<item id="1" parentID="0" restricted="1">'
            "<dc:title>Test Title</dc:title>"
            "<song:subTitle>Test Subtitle</song:subTitle>"
            "<upnp:class>object.item.audioItem.musicTrack</upnp:class>"
            "</item>"
            "</DIDL-Lite>"
        )

        objs = didl_lite.from_xml_string(broken_xml, strict=False)

        assert len(objs) == 1
        assert objs[0].title == "Test Title"
        assert "sub_title" in objs[0].__dict__
        assert objs[0].sub_title == "Test Subtitle"
        assert isinstance(objs[0], didl_lite.MusicTrack)

    def test_from_xml_string_unbound_prefix_with_prefixed_root(self) -> None:
        """Test unbound prefix recovery when the root element carries a prefix.

        The DIDL-Lite root may be written as `<didl:DIDL-Lite>` rather than
        `<DIDL-Lite>`. The namespace injection has to recognise that form and
        write the matched name back unchanged, otherwise the opening tag no
        longer matches its closing tag.
        """
        broken_xml = (
            '<didl:DIDL-Lite xmlns:didl="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
            '<didl:item id="1" parentID="0" restricted="1">'
            "<dc:title>Test Title</dc:title>"
            "<song:subTitle>Test Subtitle</song:subTitle>"
            "<upnp:class>object.item.audioItem.musicTrack</upnp:class>"
            "</didl:item>"
            "</didl:DIDL-Lite>"
        )

        objs = didl_lite.from_xml_string(broken_xml, strict=False)

        assert len(objs) == 1
        assert objs[0].title == "Test Title"
        assert objs[0].sub_title == "Test Subtitle"
        assert isinstance(objs[0], didl_lite.MusicTrack)

    def test_from_xml_string_unbound_prefix_with_ncname_characters(self) -> None:
        """Test unbound prefix recovery for prefixes holding '-', '.' or '_'.

        An XML namespace prefix is an NCName, so it may contain a hyphen, a
        period or an underscore after its first character. Recovery has to
        detect those prefixes as well, not only alphanumeric ones.
        """
        for prefix in ("my-song", "my.song", "my_song"):
            broken_xml = (
                '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/" '
                'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
                '<item id="1" parentID="0" restricted="1">'
                "<dc:title>Test Title</dc:title>"
                f"<{prefix}:subTitle>Test Subtitle</{prefix}:subTitle>"
                "<upnp:class>object.item.audioItem.musicTrack</upnp:class>"
                "</item>"
                "</DIDL-Lite>"
            )

            objs = didl_lite.from_xml_string(broken_xml, strict=False)

            assert len(objs) == 1, f"prefix {prefix} was not recovered"
            assert objs[0].title == "Test Title"
            assert isinstance(objs[0], didl_lite.MusicTrack)

    def test_music_track_artist_and_genre(self) -> None:
        """Test MusicTrack artist and genre properties."""
        track = didl_lite.MusicTrack(
            id="1",
            parent_id="0",
            title="Test",
            restricted="0",
            artist="My Artist",
            genre="My Genre",
        )

        xml = didl_lite.to_xml_string(track)

        assert b"<upnp:artist>My Artist</upnp:artist>" in xml
        assert b"<upnp:genre>My Genre</upnp:genre>" in xml

    def test_to_camel_case_is_cached(self) -> None:
        """Test to_camel_case is cached, and used cached through didl_lite."""
        assert hasattr(utils.to_camel_case, "cache_info")
        # didl_lite imports the name; it must be the cached function too.
        assert didl_lite.to_camel_case is utils.to_camel_case

        hits_before = utils.to_camel_case.cache_info().hits
        didl_lite.MusicTrack(id="0", parent_id="0", title="Title", restricted="1")
        assert utils.to_camel_case.cache_info().hits > hits_before

    @pytest.mark.parametrize("strict", [True, False])
    @pytest.mark.parametrize("name", ["self", "strict", "descriptors", "xml_el", "xmlEl", "to_xml"])
    def test_reserved_name_in_item(self, name: str, strict: bool) -> None:
        """An element named like an internal name does not break the item."""
        item = _parse_one(_didl(_item(f"<v:{name}>1</v:{name}>")), strict)
        assert isinstance(item, didl_lite.Item)
        assert item.title == "T"
        assert item.descriptors == []
        assert b"<dc:title>T</dc:title>" in didl_lite.to_xml_string(item)

    @pytest.mark.parametrize("name", ["children", "extend"])
    def test_reserved_name_in_container(self, name: str) -> None:
        """An element named like a container internal does not break the container."""
        container = _parse_one(_didl(_container(f"<v:{name}>ab</v:{name}>" + _item(""))))
        assert isinstance(container, didl_lite.Container)
        assert [type(child) for child in container] == [didl_lite.Item]

    def test_reserved_name_as_attribute(self) -> None:
        """An attribute named like an internal name does not break the item."""
        xml = _didl(_item("")).replace("<item ", '<item strict="1" ')
        item = _parse_one(xml)
        assert item.id == "1"

    def test_container_descriptor_is_not_a_child(self) -> None:
        """A descriptor of a container is not also a child of the container."""
        container = _parse_one(_didl(_container('<desc id="a" nameSpace="n">x</desc>')))
        assert isinstance(container, didl_lite.Container)
        assert len(container) == 0
        assert [descriptor.id for descriptor in container.descriptors] == ["a"]
        assert didl_lite.to_xml_string(container).count(b"<desc ") == 1

    def test_nested_item_does_not_inherit_container_class(self) -> None:
        """An item without upnp:class does not get the class of its container."""
        container = _parse_one(_didl(_container(_item("", upnp_class=""))), strict=False)
        assert isinstance(container, didl_lite.Container)
        assert len(container) == 0

    @pytest.mark.parametrize("desc", MALFORMED_DESCRIPTORS)
    def test_malformed_descriptor_strict(self, desc: str) -> None:
        """A malformed descriptor raises a DidlLiteException when strict."""
        with pytest.raises(didl_lite.DidlLiteException):
            didl_lite.from_xml_string(_didl(_item(desc)))
        with pytest.raises(didl_lite.DidlLiteException):
            didl_lite.from_xml_string(_didl(desc))

    @pytest.mark.parametrize("desc", MALFORMED_DESCRIPTORS)
    def test_malformed_descriptor_not_strict(self, desc: str) -> None:
        """Only the malformed descriptor is skipped when not strict."""
        valid = '<desc id="b" nameSpace="n">y</desc>'
        objects = didl_lite.from_xml_string(_didl(_item(desc + valid) + desc + valid), strict=False)
        assert [type(obj) for obj in objects] == [didl_lite.Item, didl_lite.Descriptor]
        assert [descriptor.id for descriptor in objects[0].descriptors] == ["b"]

    def test_vendor_element_does_not_replace_object_attribute(self) -> None:
        """A vendor element does not replace an attribute of the object."""
        item = _parse_one(_didl(_item("<v:id>other</v:id>")))
        assert item.id == "1"

    @pytest.mark.parametrize("vendor_first", [True, False])
    def test_vendor_element_does_not_replace_standard_element(self, vendor_first: bool) -> None:
        """A standard element wins from a vendor element, regardless of order."""
        elements = ["<upnp:artist>A</upnp:artist>", '<v:artist role="R">other</v:artist>']
        if vendor_first:
            elements.reverse()
        item = _parse_one(_didl(_item("".join(elements), TRACK_CLASS)))
        assert item.artist == "A"
        assert not hasattr(item, "artist_role")

    def test_vendor_element_without_standard_counterpart_is_kept(self) -> None:
        """A vendor element is still available if there is nothing it conflicts with."""
        item = _parse_one(_didl(_item('<v:subTitle lang="en">S</v:subTitle>')))
        assert item.sub_title == "S"
        assert item.sub_title_lang == "en"

    def test_repeated_element_does_not_keep_earlier_attributes(self) -> None:
        """The last repeated element wins, without attributes of earlier ones."""
        content = '<upnp:artist role="Performer">A</upnp:artist><upnp:artist>B</upnp:artist>'
        item = _parse_one(_didl(_item(content, TRACK_CLASS)))
        assert item.artist == "B"
        assert not hasattr(item, "artist_role")

    @pytest.mark.parametrize("strict", [True, False])
    def test_upnp_class_with_whitespace(self, strict: bool) -> None:
        """Whitespace around upnp:class is ignored."""
        xml = _didl(_item("", "<upnp:class>\n object.item \n</upnp:class>"))
        item = _parse_one(xml, strict)
        assert isinstance(item, didl_lite.Item)

    def test_root_upnp_class_with_whitespace(self) -> None:
        """Whitespace around the upnp:class of the root is ignored."""
        xml = _didl("<upnp:class>\n object.item \n</upnp:class>" + _item("", "<upnp:class> </upnp:class>"))
        item = _parse_one(xml, strict=False)
        assert isinstance(item, didl_lite.Item)
