# Shared hunt control projection

Pass only the single authenticated, consumed P20-904 inactive pre-roll observation and the accepted setup digest. The parent must already have verified the GameServer generation, original attempt, current actor and one-use evidence. Identity comparison here only prevents substituting data after verification. It provides no authentication by itself.

The hunt903 field is an array of three booleans (Endgame enabled, running and active), then four effective numeric GameServer percentages in Blackscale, Huurton, Transponder and Scanner order. Missing percentages remain null. Require a stable snapshot before any roll. File settings alone cannot establish runtime values or override status. The server emission hook must be integrated and verified before using this projection.
