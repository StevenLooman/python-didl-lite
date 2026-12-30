python-didl-lite 1.6.0 (2026-12-30)
===================================

Features
--------

- Add ``VideoAlbum``, ``VideoBroadcastShow`` and ``VideoBroadcastSeason``, so Kodi video albums, TV shows and seasons are kept, including their properties, when parsing DIDL-Lite containers. (#87)
- Reduce memory use and parsing time for DIDL-Lite listings. (#89)


Bugfixes
--------

- Albums (``object.container.album``) now write ``upnp:longDescription`` instead of ``dc:longDescription`` when converted to XML, so the description survives a round trip. (#90)
- Handle unusual and malformed DIDL-Lite documents better:

  - Ignore elements and attributes whose name clashes with an internal name, such as ``strict``, instead of raising a ``TypeError``.
  - No longer add the descriptors of a container to its children as well, which also wrote them twice when converting to XML.
  - With ``strict=False``, skip an item without ``upnp:class`` in a container, instead of giving it the class of the container.
  - Raise a ``DidlLiteException`` for a ``desc`` without ``id`` or ``nameSpace``, or skip it with ``strict=False``, instead of raising a ``KeyError``.
  - No longer let vendor extension elements replace standard properties with the same name.
  - No longer combine the last of a repeated element with attributes of an earlier one.
  - Ignore whitespace around ``upnp:class``. (#91)


python-didl-lite 1.5.2 (2026-10-21)
===================================

Deprecations and Removals
-------------------------

- Drop Python 3.10 support, add Python 3.15 support (#73)


Misc
----

- #71, #75


python-didl-lite 1.5.1 (2026-08-21)
===================================

Features
--------

- Add ``albumArtURI`` to ``MusicTrack`` didl_properties_defs. (#45)


Bugfixes
--------

- Fix unbound prefix recovery when ``xmlns:dlna`` is absent. Devices that emit unbound prefixes (e.g. ``<song:subTitle>``) without declaring ``xmlns:dlna`` are now handled correctly when ``strict=False``. Recovery also covers documents whose root element carries a prefix (``<didl:DIDL-Lite>``) and prefixes containing the NCName characters ``-``, ``.`` and ``_``. (#53)


Misc
----

- #39


python-didl-lite 1.5.0 (2026-01-03)
===================================

Features
--------

- Handle unbound XML prefixes when strict=False

  Allow for unbound XML prefixes when parsing with strict=False.
  This is useful for handling XML documents that may have missing
  namespace declarations. (#35)


Misc
----

- #37, #38


Changes
=======

1.4.1 (2024-11-03)

- Cater for malformed XML from WiiM pro in non-strict mode (#14, @pp81381)
- Add Python 3.13 support


1.4.0 (2023-12-16)

- Treat upnp:class as case-insensitive when in non-strict mode (@chishm)
- Raise a `DidlLiteException` when upnp:class is invalid when in strict mode (@chishm)
- Drop Python3.6 and Python3.7 support, add Python3.10, Python3.11, Python3.12 support
- Bump development dependencies


1.3.2 (2021-11-29)

- Annotate DidlObject properties that mypy doesn't see in __init__ (@chishm)


1.3.1 (2021-10-25)

- Class properties from ContentDirectory:4 (@chishm)


1.3.0 (2021-10-07)

- `DidlObject.resources` is now deprecated, use `DidlObject.res` instead
- Rename `utils.ns_tag` to `utils.expand_namespace_tag`
- Rename `utils.namespace_tag` to `utils.split_namespace_tag`
- Add `__repr__` methods to DIDL classes for easier debugging
- Allow camelCase to get and set DIDL object properties (@chishm)


1.2.6 (2021-03-04)

- Add non-strict option misbehaving devices


1.2.5 (2020-09-12)

- Save xml element for addition information


1.2.4 (2019-03-20)

- Better namespace naming


1.2.3 (2019-01-27)

- Fix infinite recursion error in DidlObject.__getattr__/Resource.__getattr__


1.2.2 (2019-01-26)

- Add `py.typed` to support PEP 561
- MyPy understands DidlObject/Descriptor have dynamic properties
- Move utility methods to utils


1.2.1 (2019-01-20)

- Typing fixes (@scop)
- Skip unknown object types on parse (@scop)
- Use defusedxml to parse XML (@scop)


1.2.0 (2018-11-03)

- Typing fixes (@scop)
- Allow unknown properties to be parsed and stored, such as albumArtURI on Items, as used by Kodi


1.1.0 (2018-08-17)

- Always set properties, even if no value was given


1.0.1 (2018-06-29)

- Use default ("") for id and parent_id


1.0.0 (2018-06-29)

- Initial release
