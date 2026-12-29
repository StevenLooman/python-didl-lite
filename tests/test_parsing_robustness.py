"""Unit tests for parsing unusual or malformed DIDL-Lite documents."""

from typing import Any

import pytest

from didl_lite import didl_lite

ITEM_CLASS = "<upnp:class>object.item</upnp:class>"
TRACK_CLASS = "<upnp:class>object.item.audioItem.musicTrack</upnp:class>"
CONTAINER_CLASS = "<upnp:class>object.container</upnp:class>"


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


@pytest.mark.parametrize("strict", [True, False])
@pytest.mark.parametrize("name", ["self", "strict", "descriptors", "xml_el", "xmlEl", "to_xml"])
def test_reserved_name_in_item(name: str, strict: bool) -> None:
    """An element named like an internal name does not break the item."""
    item = _parse_one(_didl(_item(f"<v:{name}>1</v:{name}>")), strict)
    assert isinstance(item, didl_lite.Item)
    assert item.title == "T"
    assert item.descriptors == []
    assert b"<dc:title>T</dc:title>" in didl_lite.to_xml_string(item)


@pytest.mark.parametrize("name", ["children", "extend"])
def test_reserved_name_in_container(name: str) -> None:
    """An element named like a container internal does not break the container."""
    container = _parse_one(_didl(_container(f"<v:{name}>ab</v:{name}>" + _item(""))))
    assert isinstance(container, didl_lite.Container)
    assert [type(child) for child in container] == [didl_lite.Item]


def test_reserved_name_as_attribute() -> None:
    """An attribute named like an internal name does not break the item."""
    xml = _didl(_item("")).replace("<item ", '<item strict="1" ')
    item = _parse_one(xml)
    assert item.id == "1"


def test_container_descriptor_is_not_a_child() -> None:
    """A descriptor of a container is not also a child of the container."""
    container = _parse_one(_didl(_container('<desc id="a" nameSpace="n">x</desc>')))
    assert isinstance(container, didl_lite.Container)
    assert len(container) == 0
    assert [descriptor.id for descriptor in container.descriptors] == ["a"]
    assert didl_lite.to_xml_string(container).count(b"<desc ") == 1


def test_nested_item_does_not_inherit_container_class() -> None:
    """An item without upnp:class does not get the class of its container."""
    container = _parse_one(_didl(_container(_item("", upnp_class=""))), strict=False)
    assert isinstance(container, didl_lite.Container)
    assert len(container) == 0


MALFORMED_DESCRIPTORS = ['<desc id="a">x</desc>', '<desc nameSpace="n">x</desc>']


@pytest.mark.parametrize("desc", MALFORMED_DESCRIPTORS)
def test_malformed_descriptor_strict(desc: str) -> None:
    """A malformed descriptor raises a DidlLiteException when strict."""
    with pytest.raises(didl_lite.DidlLiteException):
        didl_lite.from_xml_string(_didl(_item(desc)))
    with pytest.raises(didl_lite.DidlLiteException):
        didl_lite.from_xml_string(_didl(desc))


@pytest.mark.parametrize("desc", MALFORMED_DESCRIPTORS)
def test_malformed_descriptor_not_strict(desc: str) -> None:
    """Only the malformed descriptor is skipped when not strict."""
    valid = '<desc id="b" nameSpace="n">y</desc>'
    objects = didl_lite.from_xml_string(_didl(_item(desc + valid) + desc + valid), strict=False)
    assert [type(obj) for obj in objects] == [didl_lite.Item, didl_lite.Descriptor]
    assert [descriptor.id for descriptor in objects[0].descriptors] == ["b"]


def test_vendor_element_does_not_replace_object_attribute() -> None:
    """A vendor element does not replace an attribute of the object."""
    item = _parse_one(_didl(_item("<v:id>other</v:id>")))
    assert item.id == "1"


@pytest.mark.parametrize("vendor_first", [True, False])
def test_vendor_element_does_not_replace_standard_element(vendor_first: bool) -> None:
    """A standard element wins from a vendor element, regardless of order."""
    elements = ["<upnp:artist>A</upnp:artist>", '<v:artist role="R">other</v:artist>']
    if vendor_first:
        elements.reverse()
    item = _parse_one(_didl(_item("".join(elements), TRACK_CLASS)))
    assert item.artist == "A"
    assert not hasattr(item, "artist_role")


def test_vendor_element_without_standard_counterpart_is_kept() -> None:
    """A vendor element is still available if there is nothing it conflicts with."""
    item = _parse_one(_didl(_item('<v:subTitle lang="en">S</v:subTitle>')))
    assert item.sub_title == "S"
    assert item.sub_title_lang == "en"


def test_repeated_element_does_not_keep_earlier_attributes() -> None:
    """The last repeated element wins, without attributes of earlier ones."""
    content = '<upnp:artist role="Performer">A</upnp:artist><upnp:artist>B</upnp:artist>'
    item = _parse_one(_didl(_item(content, TRACK_CLASS)))
    assert item.artist == "B"
    assert not hasattr(item, "artist_role")


@pytest.mark.parametrize("strict", [True, False])
def test_upnp_class_with_whitespace(strict: bool) -> None:
    """Whitespace around upnp:class is ignored."""
    xml = _didl(_item("", "<upnp:class>\n object.item \n</upnp:class>"))
    item = _parse_one(xml, strict)
    assert isinstance(item, didl_lite.Item)


def test_root_upnp_class_with_whitespace() -> None:
    """Whitespace around the upnp:class of the root is ignored."""
    xml = _didl("<upnp:class>\n object.item \n</upnp:class>" + _item("", "<upnp:class> </upnp:class>"))
    item = _parse_one(xml, strict=False)
    assert isinstance(item, didl_lite.Item)
