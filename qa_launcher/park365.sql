CREATE TRIGGER IF NOT EXISTS studio_185_park365
BEFORE UPDATE OF body ON board
WHEN json_extract(OLD.body,'$.jobs.W3-185-redeed.status')='parked'
 AND json_type(OLD.body,'$.jobs.W3-185-redeed.pause365')='object'
 AND (json_extract(OLD.body,'$.jobs.W3-185-redeed') IS NOT json_extract(NEW.body,'$.jobs.W3-185-redeed')
   OR json_extract(OLD.body,'$.members.W2') IS NOT json_extract(NEW.body,'$.members.W2')
   OR json_extract(OLD.body,'$.setup.slots.gamma') IS NOT json_extract(NEW.body,'$.setup.slots.gamma'))
BEGIN SELECT RAISE(ABORT,'Retain disconnected SWG-185 checkpoint'); END
