"""Projection only. The parent authenticates, consumes and binds this one control."""
from math import isfinite

NAMES=tuple("scavengerHunt"+name+"Chance" for name in ("Blackscale","Huurton","Transponder","Scanner"))

def project(receipt, *, authenticated_control, expected_setup):
    # Scope verification and one-use persistence belong to the existing hunt.
    if (receipt is not authenticated_control or receipt["phase"]!="inactive-before-roll"
            or receipt["setup"]!=expected_setup or receipt["rolls"]!=0 or type(receipt["rolls"]) is not int):
        raise ValueError("unmatched hunt control")
    row=receipt["hunt903"]
    if type(row) is not list or len(row)!=7 or any(type(v) is not bool for v in row[:3]):
        raise ValueError("invalid state")
    enabled,running,active,*rates=row
    if any(v is not None and (type(v) not in (int,float) or not 0<v<=100 or not isfinite(v)) for v in rates):
        raise ValueError("invalid percentage")
    return dict(enabled=enabled,running=running,active=active,percent=dict(zip(NAMES,rates)),
                all_five=None if None in rates else all(v==5 for v in rates),
                inactive_control=not active and not running)
