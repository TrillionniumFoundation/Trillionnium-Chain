"""Live input-count identities and a conditional full-payload coverage requirement."""
from verify_pager import check,v


def width(h):
    return 49508+51456*((h-1)%16<10) if h else 0


def volume(h):
    return h*49508+51456*(10*(h//16)+min(h%16,10))


def phase(h):
    # Includes the parent scans plus the fixed publication and readback work.
    parent=volume(h-1)
    return ((2*parent+5*width(h-1)+4*width(h),4*h+17,2),
            (parent+2*width(h),2*h+4,1))


def working_set(x):
    t=x["tail"]
    first=len(x["rows"])+1
    target,page=x["first_pager"][:2]
    nominal=-target*1024
    whole_pages=nominal//page
    totals=[0,0,0]
    reloads=0
    for h,entry in enumerate(t["meters"],first):
        for counter,expected in zip(entry[3:5],phase(h),strict=True):
            actual=[counter[v.prior.FIELDS.index(k)]
                    for k in ("packet_bytes_observed","record_calls","verify_history_calls")]
            check(actual==list(expected),"complete input model after handover")
            totals=[a+b for a,b in zip(totals,actual,strict=True)]
        reloads+=3*max(0,(volume(h-1)+page-1)//page-whole_pages)
    last=first+len(t["meters"])-1
    threshold=1
    while volume(threshold)<=nominal:
        threshold+=1
    check(volume(threshold-1)<=nominal<volume(threshold),"payload capacity crossing")
    return dict(first_payload_over_target=threshold,packet_bytes=totals[0],record_calls=totals[1],walks=totals[2],tip=last,
                prior_payload_bytes=volume(first-1),final_payload_bytes=volume(last),
                full_payload_page_floor=(volume(last)+page-1)//page,
                nominal_pages=whole_pages,
                minimum_reloads_if_strict_three_scans=reloads)
