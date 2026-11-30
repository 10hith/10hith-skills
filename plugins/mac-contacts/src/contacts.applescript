-- contacts.applescript — query and output engine for mac-contacts.
--
-- Invoked only by bin/mac-contacts, which validates every argument first and
-- passes canonical key/value pairs through argv. This script never modifies
-- Contacts: it only reads properties of people and groups.
--
-- Records reach the query engine in one shape, from either source:
--   live     bulk property reads from the Contacts app
--   fixture  a synthetic JSON file (test seam, see AGENTS.md)
--
-- Errors are raised with numbers the shell maps to exit codes:
--   9002 invalid argument (2), 9003 Automation denied (3),
--   9004 Contacts unavailable (4), anything else unexpected (1).

use AppleScript version "2.4"
use framework "Foundation"
use scripting additions

property ERR_ARGS : 9002
property ERR_PERMISSION : 9003
property ERR_UNAVAILABLE : 9004
property ALL_FIELDS : {"id", "name", "first_name", "last_name", "organization", "phones", "emails"}

-- Canonical options (set by parseArgs).
property optCommand : ""
property optQuery : ""
property optSearchFields : {"name", "phone", "email", "organization"}
property optExact : false
property optGroup : ""
property optFormat : "json"
property optPretty : false
property optFields : {}
property optSort : "id"
property optOffset : 0
property optLimit : 0
property optUnique : false
property optPhone44 : false
property optFixture : ""

on run argv
	parseArgs(argv)
	if optCommand is "groups" then
		emit(renderGroups(acquireGroups()))
		return
	end if
	if optCommand is "count" and optQuery is "" and optGroup is "" and not optUnique then
		-- Cheap native count; equivalent to the full count of `list`.
		emit(renderCount(acquireTotalCount()))
		return
	end if

	set recs to enrichRecords(acquireContacts())
	set recs to matchRecords(recs)
	if optCommand is not "count" or optUnique then
		set recs to sortRecords(recs)
		set recs to projectRecords(recs)
		if optUnique then set recs to dedupeRecords(recs)
	end if
	set total to (recs's |count|()) as integer
	if optCommand is "count" then
		emit(renderCount(total))
		return
	end if
	emit(renderContacts(paginate(recs, total), total))
	return
end run

-- ---------------------------------------------------------------- arguments

on parseArgs(argv)
	set optFields to ALL_FIELDS
	set n to count argv
	set i to 1
	repeat while i < n
		set k to item i of argv
		set v to item (i + 1) of argv
		if k is "command" then
			set optCommand to v
		else if k is "query" then
			set optQuery to v
		else if k is "field" then
			if v is not "" then set optSearchFields to splitText(v, ",")
		else if k is "exact" then
			set optExact to (v is "1")
		else if k is "group" then
			set optGroup to v
		else if k is "format" then
			set optFormat to v
		else if k is "pretty" then
			set optPretty to (v is "1")
		else if k is "fields" then
			if v is not "" then set optFields to splitText(v, ",")
		else if k is "sort" then
			set optSort to v
		else if k is "offset" then
			set optOffset to v as integer
		else if k is "limit" then
			set optLimit to v as integer
		else if k is "unique" then
			set optUnique to (v is "1")
		else if k is "phone_format" then
			set optPhone44 to (v is "44")
		else if k is "fixture" then
			set optFixture to v
		else
			error "Internal: unknown option key " & k number ERR_ARGS
		end if
		set i to i + 2
	end repeat
	if optCommand is "" then error "Internal: no command" number ERR_ARGS
end parseArgs

-- ---------------------------------------------------------------- acquisition

on acquireContacts()
	if optFixture is not "" then return fixtureContacts()
	if optCommand is "get" then return liveContactsById(optQuery)
	if optGroup is not "" then return liveContactsInGroup(optGroup)
	return liveContactsAll()
end acquireContacts

on acquireGroups()
	if optFixture is not "" then
		set gs to (fixtureData()'s objectForKey:"groups")
		if gs is missing value then return {}
		set out to {}
		repeat with g in (gs as list)
			set end of out to {|id|:asText(|id| of g), |name|:asText(|name| of g)}
		end repeat
		return out
	end if
	try
		tell application "Contacts"
			set gIds to id of every group
			set gNames to name of every group
		end tell
	on error m number n
		liveError(m, n)
	end try
	set out to {}
	repeat with i from 1 to count gIds
		set end of out to {|id|:asText(item i of gIds), |name|:asText(item i of gNames)}
	end repeat
	return out
end acquireGroups

on acquireTotalCount()
	if optFixture is not "" then
		return ((fixtureData()'s objectForKey:"contacts")'s |count|()) as integer
	end if
	try
		tell application "Contacts" to set n to count every person
	on error m number n
		liveError(m, n)
	end try
	return n
end acquireTotalCount

-- Fixture: {"contacts": [raw records], "groups": [{"id","name","members"}]}
property fixtureCache : missing value

on fixtureData()
	if fixtureCache is not missing value then return fixtureCache
	set d to current application's NSData's dataWithContentsOfFile:optFixture
	if d is missing value then error "Cannot read fixture file: " & optFixture number 1
	set obj to current application's NSJSONSerialization's JSONObjectWithData:d options:0 |error|:(missing value)
	if obj is missing value then error "Fixture is not valid JSON: " & optFixture number 1
	set fixtureCache to obj
	return obj
end fixtureData

on fixtureContacts()
	set arr to (fixtureData()'s objectForKey:"contacts")
	if arr is missing value then set arr to current application's NSArray's array()
	if optCommand is "get" then
		set arr to arr's filteredArrayUsingPredicate:(pred("%K == %@", {"id", optQuery}))
	else if optGroup is not "" then
		set memberIds to missing value
		set gs to (fixtureData()'s objectForKey:"groups")
		if gs is not missing value then
			repeat with g in (gs as list)
				if asText(|id| of g) is optGroup then
					set memberIds to |members| of g
					exit repeat
				end if
			end repeat
		end if
		if memberIds is missing value then error "Unknown group ID: " & optGroup number ERR_ARGS
		set arr to arr's filteredArrayUsingPredicate:(pred("%K IN %@", {"id", memberIds}))
	end if
	return arr as list
end fixtureContacts

-- Live reads use bulk property retrieval: one Apple event per property.
on liveContactsAll()
	try
		tell application "Contacts"
			set theIds to id of every person
			set theNames to name of every person
			set theFirst to first name of every person
			set theLast to last name of every person
			set theOrgs to organization of every person
			set phVals to value of every phone of every person
			set phLbls to label of every phone of every person
			set emVals to value of every email of every person
			set emLbls to label of every email of every person
		end tell
	on error m number n
		liveError(m, n)
	end try
	return assembleLive(theIds, theNames, theFirst, theLast, theOrgs, phVals, phLbls, emVals, emLbls)
end liveContactsAll

on liveContactsInGroup(gid)
	try
		tell application "Contacts"
			set gIds to id of every group
			if gIds does not contain {gid} then error "Unknown group ID: " & gid number ERR_ARGS
			set g to first group whose id is gid
			set theIds to id of every person of g
			set theNames to name of every person of g
			set theFirst to first name of every person of g
			set theLast to last name of every person of g
			set theOrgs to organization of every person of g
			set phVals to value of every phone of every person of g
			set phLbls to label of every phone of every person of g
			set emVals to value of every email of every person of g
			set emLbls to label of every email of every person of g
		end tell
	on error m number n
		liveError(m, n)
	end try
	return assembleLive(theIds, theNames, theFirst, theLast, theOrgs, phVals, phLbls, emVals, emLbls)
end liveContactsInGroup

on liveContactsById(cid)
	try
		tell application "Contacts"
			set theIds to id of (every person whose id is cid)
			set theNames to name of (every person whose id is cid)
			set theFirst to first name of (every person whose id is cid)
			set theLast to last name of (every person whose id is cid)
			set theOrgs to organization of (every person whose id is cid)
			set phVals to value of every phone of (every person whose id is cid)
			set phLbls to label of every phone of (every person whose id is cid)
			set emVals to value of every email of (every person whose id is cid)
			set emLbls to label of every email of (every person whose id is cid)
		end tell
	on error m number n
		liveError(m, n)
	end try
	return assembleLive(theIds, theNames, theFirst, theLast, theOrgs, phVals, phLbls, emVals, emLbls)
end liveContactsById

on liveError(m, n)
	if n is in {ERR_ARGS, ERR_PERMISSION, ERR_UNAVAILABLE} then error m number n
	if n is -1743 then error "Not authorized to send Apple events to Contacts. Allow the launching app under System Settings > Privacy & Security > Automation > Contacts." number ERR_PERMISSION
	if n is in {-600, -609, -10810, -10814, -10661, -43} then error "Contacts is unavailable: " & m number ERR_UNAVAILABLE
	if n is -1712 then error "Timed out waiting for Contacts (an Automation consent prompt may be waiting): " & m number n
	error m number n
end liveError

on assembleLive(theIds, theNames, theFirst, theLast, theOrgs, phVals, phLbls, emVals, emLbls)
	script L
		property ids : theIds
		property nms : theNames
		property fns : theFirst
		property lns : theLast
		property orgs : theOrgs
		property pv : phVals
		property pl : phLbls
		property ev : emVals
		property el : emLbls
		property out : {}
	end script
	set n to count L's ids
	repeat with lst in {L's nms, L's fns, L's lns, L's orgs, L's pv, L's pl, L's ev, L's el}
		if (count lst) is not n then error "Contacts changed while being read; retry." number 1
	end repeat
	repeat with i from 1 to n
		set phones to {}
		set vs to item i of L's pv
		set ls to item i of L's pl
		repeat with j from 1 to count vs
			set end of phones to {|label|:item j of ls, |value|:item j of vs}
		end repeat
		set emails to {}
		set vs to item i of L's ev
		set ls to item i of L's el
		repeat with j from 1 to count vs
			set end of emails to {|label|:item j of ls, |value|:item j of vs}
		end repeat
		set end of L's out to {|id|:item i of L's ids, |name|:item i of L's nms, |first_name|:item i of L's fns, |last_name|:item i of L's lns, |organization|:item i of L's orgs, |phones|:phones, |emails|:emails}
	end repeat
	return L's out
end assembleLive

-- ---------------------------------------------------------------- records

-- Normalize raw records (missing values -> "", labels cleaned, phone forms
-- precomputed) and return an NSArray of dictionaries.
on enrichRecords(rawList)
	script S
		property src : rawList
		property out : {}
	end script
	repeat with i from 1 to count S's src
		set r to item i of S's src
		set cid to ""
		set nm to ""
		set fn to ""
		set ln to ""
		set org to ""
		set rawPhones to {}
		set rawEmails to {}
		try
			set cid to asText(|id| of r)
		end try
		try
			set nm to asText(|name| of r)
		end try
		try
			set fn to asText(|first_name| of r)
		end try
		try
			set ln to asText(|last_name| of r)
		end try
		try
			set org to asText(|organization| of r)
		end try
		try
			set rawPhones to |phones| of r
		end try
		try
			set rawEmails to |emails| of r
		end try
		if rawPhones is missing value then set rawPhones to {}
		if rawEmails is missing value then set rawEmails to {}

		set phones to {}
		set phones44 to {}
		set phoneDigits to {}
		repeat with p in rawPhones
			set {l, v} to labelValue(contents of p)
			set {d, nrm} to phoneParts(v)
			set end of phones to {|label|:l, |value|:v, |normalized|:nrm}
			if nrm is "" then
				set end of phones44 to {|label|:l, |value|:v, |normalized|:nrm}
			else
				set end of phones44 to {|label|:l, |value|:nrm, |normalized|:nrm}
			end if
			set end of phoneDigits to d
		end repeat
		set emails to {}
		repeat with e in rawEmails
			set {l, v} to labelValue(contents of e)
			set end of emails to {|label|:l, |value|:v}
		end repeat
		set end of S's out to {|id|:cid, |name|:nm, |first_name|:fn, |last_name|:ln, |organization|:org, |phones|:phones, |emails|:emails, |phones_44|:phones44, |phone_digits|:phoneDigits}
	end repeat
	return current application's NSArray's arrayWithArray:(S's out)
end enrichRecords

on labelValue(entry)
	set l to ""
	set v to ""
	try
		set l to cleanLabel(asText(|label| of entry))
	end try
	try
		set v to asText(|value| of entry)
	end try
	return {l, v}
end labelValue

-- Contacts may expose built-in labels as "_$!<Mobile>!$_".
on cleanLabel(l)
	if l starts with "_$!<" and l ends with ">!$_" and (length of l) > 8 then
		return text 5 thru -5 of l
	end if
	return l
end cleanLabel

-- Pure AppleScript on purpose: per-value Objective-C calls dominate run time.
-- JSON null already arrives as missing value after `as list`.
on asText(x)
	if x is missing value then return ""
	return x as text
end asText

-- ---------------------------------------------------------------- phones

-- Returns {digits, normalized}.
--   digits      every digit before any extension marker
--   normalized  international digits without "+": UK numbers become 44...,
--               explicit international numbers keep their own country code,
--               unfamiliar formats fall back to their digits.
-- Extensions (text after a letter, ";", "," or "#" once digits have started)
-- are dropped; they are outside the v1 matching contract.
on phoneParts(v)
	if v is "" then return {"", ""}
	-- Scan code points: much faster than comparing characters as text.
	set cps to id of v
	if class of cps is integer then set cps to {cps}
	set ds to {}
	set plusSeen to false
	repeat with cp in cps
		set k to contents of cp
		if k ≥ 48 and k ≤ 57 then -- 0-9
			set end of ds to k
		else if ds is {} then
			if k is 43 then set plusSeen to true -- "+" before any digit
		else if k is 59 or k is 44 or k is 35 or (k ≥ 65 and k ≤ 90) or (k ≥ 97 and k ≤ 122) then
			exit repeat -- ";" "," "#" or an ASCII letter starts an extension
		end if
	end repeat
	if ds is {} then return {"", ""}
	set d to string id ds
	set n to length of d
	if plusSeen then
		set intl to d
	else if d starts with "00" then
		if n ≤ 2 then return {d, d}
		set intl to text 3 thru -1 of d
	else if d starts with "0" then
		-- UK trunk prefix: convert only complete national numbers.
		if n is 10 or n is 11 then return {d, "44" & (text 2 thru -1 of d)}
		return {d, d}
	else
		set intl to d
	end if
	-- "+44 (0)20..." and "0044 0..." carry a redundant trunk zero.
	if intl starts with "440" and (length of intl) > 3 then set intl to "44" & (text 4 thru -1 of intl)
	return {d, intl}
end phoneParts

on isPhoneLike(q)
	set hasDigit to false
	repeat with ch in (characters of q)
		set c to contents of ch
		if c is in "0123456789" then
			set hasDigit to true
		else if c is not in " +-().	" then
			return false
		end if
	end repeat
	return hasDigit
end isPhoneLike

-- ---------------------------------------------------------------- query

on pred(fmt, args)
	return current application's NSPredicate's predicateWithFormat:fmt argumentArray:args
end pred

on matchRecords(recs)
	if optCommand is "get" then
		return recs's filteredArrayUsingPredicate:(pred("%K == %@", {"id", optQuery}))
	end if
	if optCommand is "lookup" then
		set {qd, qn} to phoneParts(optQuery)
		return recs's filteredArrayUsingPredicate:(pred("ANY phones.normalized == %@", {qn}))
	end if
	if optQuery is "" then return recs

	set q to optQuery
	if optExact then
		set op to "==[c]"
	else
		set op to "CONTAINS[c]"
	end if
	set subs to {}
	if optSearchFields contains "name" then
		repeat with k in {"name", "first_name", "last_name"}
			set end of subs to pred("%K " & op & " %@", {contents of k, q})
		end repeat
	end if
	if optSearchFields contains "organization" then
		set end of subs to pred("%K " & op & " %@", {"organization", q})
	end if
	if optSearchFields contains "email" then
		set end of subs to pred("ANY emails.value " & op & " %@", {q})
	end if
	if optSearchFields contains "phone" then
		set {qd, qn} to phoneParts(q)
		if optExact then
			if qn is not "" then set end of subs to pred("ANY phones.normalized == %@", {qn})
		else
			set end of subs to pred("ANY phones.value CONTAINS[c] %@", {q})
			if qd is not "" and isPhoneLike(q) then
				set end of subs to pred("ANY phone_digits CONTAINS %@", {qd})
				set end of subs to pred("ANY phones.normalized CONTAINS %@", {qd})
				if qn is not qd then set end of subs to pred("ANY phones.normalized CONTAINS %@", {qn})
			end if
		end if
	end if
	if subs is {} then return current application's NSArray's array()
	set p to current application's NSCompoundPredicate's orPredicateWithSubpredicates:subs
	return recs's filteredArrayUsingPredicate:p
end matchRecords

on sortRecords(recs)
	set byId to current application's NSSortDescriptor's sortDescriptorWithKey:"id" ascending:true selector:"compare:"
	if optSort is "name" then
		set byName to current application's NSSortDescriptor's sortDescriptorWithKey:"name" ascending:true selector:"localizedCaseInsensitiveCompare:"
		return recs's sortedArrayUsingDescriptors:{byName, byId}
	end if
	return recs's sortedArrayUsingDescriptors:{byId}
end sortRecords

-- Apply phone output formatting and field projection.
on projectRecords(recs)
	set keys to current application's NSArray's arrayWithArray:optFields
	set swapPhones to optPhone44 and (optFields contains "phones")
	set out to current application's NSMutableArray's arrayWithCapacity:(recs's |count|())
	repeat with i from 0 to ((recs's |count|()) as integer) - 1
		set r to (recs's objectAtIndex:i)
		set pr to (r's dictionaryWithValuesForKeys:keys)
		if swapPhones then
			set pr to pr's mutableCopy()
			(pr's setObject:(r's objectForKey:"phones_44") forKey:"phones")
		end if
		(out's addObject:pr)
	end repeat
	return out
end projectRecords

-- Drop records whose projection is identical to an earlier one.
on dedupeRecords(recs)
	set n to (recs's |count|()) as integer
	if n < 2 then return recs
	-- Key each record by its projected fields, built in AppleScript (one
	-- conversion) rather than one Objective-C call per record.
	script K
		property recList : recs as list
		property keys : {}
	end script
	repeat with i from 1 to n
		set r to item i of K's recList
		set parts to {}
		repeat with f in optFields
			set f to contents of f
			if f is "phones" or f is "emails" then
				set end of parts to jsonEntries(fieldOf(r, f))
			else
				set end of parts to jsonString(fieldOf(r, f))
			end if
		end repeat
		set end of K's keys to joinText(parts, ",")
	end repeat
	set keys to K's keys
	set uniqueKeys to (current application's NSOrderedSet's orderedSetWithArray:keys)'s array()
	set byKey to current application's NSDictionary's dictionaryWithObjects:recs forKeys:keys
	return byKey's objectsForKeys:uniqueKeys notFoundMarker:""
end dedupeRecords

on paginate(recs, total)
	if optOffset ≥ total then return current application's NSArray's array()
	set len to total - optOffset
	if optLimit > 0 and optLimit < len then set len to optLimit
	return recs's subarrayWithRange:{location:optOffset, |length|:len}
end paginate

-- ---------------------------------------------------------------- output

on emit(s)
	set ns to current application's NSString's stringWithString:(s & linefeed)
	set d to ns's dataUsingEncoding:(current application's NSUTF8StringEncoding)
	(current application's NSFileHandle's fileHandleWithStandardOutput())'s writeData:d
end emit

on toJSON(obj, pretty)
	set opts to 10 -- NSJSONWritingSortedKeys (2) + NSJSONWritingWithoutEscapingSlashes (8)
	if pretty then set opts to opts + 1 -- NSJSONWritingPrettyPrinted
	set {d, e} to current application's NSJSONSerialization's dataWithJSONObject:obj options:opts |error|:(reference)
	if d is missing value then error "JSON serialization failed: " & ((e's localizedDescription()) as text) number 1
	return (current application's NSString's alloc()'s initWithData:d encoding:(current application's NSUTF8StringEncoding)) as text
end toJSON

on renderContacts(page, total)
	set n to (page's |count|()) as integer
	if optFormat is "json" then
		set out to current application's NSMutableDictionary's dictionary()
		out's setObject:n forKey:"count"
		out's setObject:total forKey:"total"
		out's setObject:page forKey:"contacts"
		if optCommand is in {"search", "lookup"} then out's setObject:optQuery forKey:"query"
		return toJSON(out, optPretty)
	end if
	-- CSV and text walk the page as AppleScript records (one conversion)
	-- instead of making Objective-C calls per field.
	script P
		property recs : page as list
		property outLines : {}
	end script
	if optFormat is "csv" then
		set end of P's outLines to joinCSV(optFields)
		repeat with i from 1 to n
			set r to item i of P's recs
			set cells to {}
			repeat with f in optFields
				set f to contents of f
				if f is "phones" or f is "emails" then
					set end of cells to jsonEntries(fieldOf(r, f))
				else
					set end of cells to fieldOf(r, f)
				end if
			end repeat
			set end of P's outLines to joinCSV(cells)
		end repeat
		return joinText(P's outLines, linefeed)
	end if
	if n is 0 then return "No contacts found (total " & total & ")."
	set end of P's outLines to "Showing " & (optOffset + 1) & "-" & (optOffset + n) & " of " & total & " contacts"
	set showName to optFields contains "name"
	repeat with i from 1 to n
		set r to item i of P's recs
		set end of P's outLines to ""
		set headline to ""
		if showName then set headline to |name| of r
		if headline is "" then set headline to "(no name)"
		set end of P's outLines to headline
		repeat with f in optFields
			set f to contents of f
			if f is "phones" or f is "emails" then
				set entryKind to text 1 thru -2 of f
				repeat with entry in fieldOf(r, f)
					set l to |label| of entry
					if l is "" then
						set end of P's outLines to "  " & entryKind & ": " & (|value| of entry)
					else
						set end of P's outLines to "  " & entryKind & " (" & l & "): " & (|value| of entry)
					end if
				end repeat
			else if f is not "name" then
				set v to fieldOf(r, f)
				if v is not "" then set end of P's outLines to "  " & f & ": " & v
			end if
		end repeat
	end repeat
	return joinText(P's outLines, linefeed)
end renderContacts

on fieldOf(r, f)
	if f is "id" then return |id| of r
	if f is "name" then return |name| of r
	if f is "first_name" then return |first_name| of r
	if f is "last_name" then return |last_name| of r
	if f is "organization" then return |organization| of r
	if f is "phones" then return |phones| of r
	if f is "emails" then return |emails| of r
	error "Internal: unknown field " & f number 1
end fieldOf

-- Compact JSON for a phones/emails array, byte-identical to the JSON output
-- (sorted keys, unescaped "/").
on jsonEntries(entries)
	set parts to {}
	repeat with e in entries
		set e to contents of e
		set hasNormalized to true
		try
			set nrm to |normalized| of e
		on error
			set hasNormalized to false
		end try
		if hasNormalized then
			set end of parts to "{\"label\":" & jsonString(|label| of e) & ",\"normalized\":" & jsonString(nrm) & ",\"value\":" & jsonString(|value| of e) & "}"
		else
			set end of parts to "{\"label\":" & jsonString(|label| of e) & ",\"value\":" & jsonString(|value| of e) & "}"
		end if
	end repeat
	return "[" & joinText(parts, ",") & "]"
end jsonEntries

on jsonString(s)
	set s to s as text
	if s contains "\\" then set s to replaceText(s, "\\", "\\\\")
	if s contains "\"" then set s to replaceText(s, "\"", "\\\"")
	set cps to id of s
	if class of cps is integer then set cps to {cps}
	repeat with cp in cps
		if (contents of cp) < 32 then
			-- Rare: escape control characters one by one.
			repeat with k from 0 to 31
				set ch to character id k
				if s contains ch then
					if k is 10 then
						set esc to "\\n"
					else if k is 13 then
						set esc to "\\r"
					else if k is 9 then
						set esc to "\\t"
					else if k is 8 then
						set esc to "\\b"
					else if k is 12 then
						set esc to "\\f"
					else
						set esc to "\\u00" & (item ((k div 16) + 1) of "0123456789abcdef") & (item ((k mod 16) + 1) of "0123456789abcdef")
					end if
					set s to replaceText(s, ch, esc)
				end if
			end repeat
			exit repeat
		end if
	end repeat
	return "\"" & s & "\""
end jsonString

on renderCount(total)
	if optFormat is "json" then
		set out to current application's NSMutableDictionary's dictionary()
		out's setObject:total forKey:"count"
		if optQuery is not "" then out's setObject:optQuery forKey:"query"
		return toJSON(out, optPretty)
	else if optFormat is "csv" then
		return "count" & linefeed & total
	end if
	return total as text
end renderCount

on renderGroups(groupList)
	set arr to current application's NSArray's arrayWithArray:groupList
	set byName to current application's NSSortDescriptor's sortDescriptorWithKey:"name" ascending:true selector:"localizedCaseInsensitiveCompare:"
	set byId to current application's NSSortDescriptor's sortDescriptorWithKey:"id" ascending:true selector:"compare:"
	set arr to arr's sortedArrayUsingDescriptors:{byName, byId}
	set n to (arr's |count|()) as integer
	if optFormat is "json" then
		set out to current application's NSMutableDictionary's dictionary()
		out's setObject:n forKey:"count"
		out's setObject:arr forKey:"groups"
		return toJSON(out, optPretty)
	end if
	set outLines to {}
	if optFormat is "csv" then set end of outLines to "id,name"
	repeat with g in (arr as list)
		if optFormat is "csv" then
			set end of outLines to joinCSV({|id| of g, |name| of g})
		else
			set end of outLines to (|name| of g) & tab & (|id| of g)
		end if
	end repeat
	if outLines is {} then return "No groups found."
	return joinText(outLines, linefeed)
end renderGroups

-- ---------------------------------------------------------------- text utils

on csvCell(s)
	set s to s as text
	if s contains "\"" or s contains "," or s contains linefeed or s contains return then
		return "\"" & replaceText(s, "\"", "\"\"") & "\""
	end if
	return s
end csvCell

on joinCSV(cells)
	set out to {}
	repeat with c in cells
		set end of out to csvCell(contents of c)
	end repeat
	return joinText(out, ",")
end joinCSV

on splitText(s, delim)
	set saved to AppleScript's text item delimiters
	set AppleScript's text item delimiters to delim
	set parts to text items of s
	set AppleScript's text item delimiters to saved
	return parts
end splitText

on joinText(parts, delim)
	set saved to AppleScript's text item delimiters
	set AppleScript's text item delimiters to delim
	set s to parts as text
	set AppleScript's text item delimiters to saved
	return s
end joinText

on replaceText(s, a, b)
	return joinText(splitText(s, a), b)
end replaceText
