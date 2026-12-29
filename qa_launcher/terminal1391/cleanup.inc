
# U1391. Pure matching only. Studio owns atomic terminal.done, trusted result
# observation, peer disappearance, normal leave and the exclusive resource lock.
def terminal1391_end(setup, outcome):
    need(type(setup) is dict and setup.get("status")=="ready" and outcome in ("done","abort"),"terminal end")
    raw=setup["raw"]
    need(type(raw) is bytes and sha(raw)==setup["sha"],"setup digest")
    r=decode(raw)
    need(r==setup["row"] and r["recipe"]=="entertainer367" and
         re.fullmatch("[a-f0-9]{64}",r["request_sha"]),"setup binding")
    ready(ENT,r)
    return f'T1391|{r["request_sha"]}|{sha(raw)}|{r["target"]}|{outcome}'.encode("ascii")


def terminal1391_cleanup(setup, sent, result, received_ms):
    need(type(sent) is bytes and type(result) is bytes and 0<len(result)<=2048,"cleanup inputs")
    r=decode(result)
    need(type(r) is dict and r.keys()==COMMON|{"fixture","target","child","end","absent","map_visible"}
         and sent==terminal1391_end(setup,r["end"]),"cleanup receipt")
    a=setup["row"]
    need(all(r[k]==a[k] for k in COMMON-{"observed_ms"}) and r["fixture"]==a["fixture"]
         and r["target"]==a["target"] and ident(r["child"]) and r["child"] not in (a["actor"],a["target"])
         and r["absent"] is True and r["map_visible"] is False and
         type(r["observed_ms"]) is type(received_ms) is int and
         a["observed_ms"]<=r["observed_ms"]<=received_ms,"cleanup mismatch")
    return r["end"]  # abort remains partial. No verdict or release.
