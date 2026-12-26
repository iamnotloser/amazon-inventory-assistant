"""Authorization policy primitives; not yet connected to the demo API.

Identity and ownership records must be verified by the caller. Deny by default.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Principal:
    tenant: str
    open_id: str
    active: bool = True

@dataclass(frozen=True)
class Assignment:
    tenant: str
    owner_open_id: str
    shop: str
    site: str
    sku: str

def visible_keys(principal: Principal, assignments: list[Assignment], *, mapping_verified: bool, sync_fresh: bool):
    if not principal.active or not principal.tenant or not principal.open_id or not mapping_verified or not sync_fresh:
        return frozenset()
    return frozenset((a.shop,a.site,a.sku) for a in assignments
                     if a.tenant == principal.tenant and a.owner_open_id == principal.open_id
                     and a.shop and a.site and a.sku)

def filter_rows(principal: Principal, assignments: list[Assignment], rows: list[dict], *, mapping_verified: bool, sync_fresh: bool):
    allowed=visible_keys(principal,assignments,mapping_verified=mapping_verified,sync_fresh=sync_fresh)
    return [row for row in rows if (row.get('shop'),row.get('site'),row.get('sku')) in allowed]
