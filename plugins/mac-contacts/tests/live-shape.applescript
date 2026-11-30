-- Exercises the live-only handlers (assembleLive, liveError) with lists
-- shaped like Apple-event results, without contacting Contacts.
-- Usage: osascript tests/live-shape.applescript /path/to/compiled-engine.scpt

use AppleScript version "2.4"
use framework "Foundation"
use scripting additions
on run argv
	set eng to load script ((item 1 of argv) as POSIX file)
	set msgs to {}
	set raw to eng's assembleLive({"L-1", "L-2"}, {"Live One", missing value}, {"Live", missing value}, {"One", missing value}, {missing value, "Org"}, {{"07700 900123", "+1 555 0100"}, {}}, {{"_$!<Mobile>!$_", missing value}, {}}, {{"one@example.com"}, {}}, {{missing value}, {}})
	set recs to eng's enrichRecords(raw)
	set {d, e} to current application's NSJSONSerialization's dataWithJSONObject:recs options:2 |error|:(reference)
	set end of msgs to (current application's NSString's alloc()'s initWithData:d encoding:4) as text
	repeat with c in {-1743, -600, -10814, -1712, -2700, 9002}
		try
			eng's liveError("msg", contents of c)
		on error m number n
			set end of msgs to (contents of c as text) & " -> " & n & " " & m
		end try
	end repeat
	try
		eng's assembleLive({"L-1", "L-2"}, {"a"}, {"a", "b"}, {"a", "b"}, {"a", "b"}, {{}, {}}, {{}, {}}, {{}, {}}, {{}, {}})
		set end of msgs to "mismatch: NO ERROR"
	on error m number n
		set end of msgs to "mismatch -> " & n & " " & m
	end try
	set AppleScript's text item delimiters to linefeed
	return msgs as text
end run
