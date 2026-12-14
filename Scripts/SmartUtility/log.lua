local log = { verbose = false }

function log.write(fmt, ...)
    print("[SmartUtility] " .. fmt:format(...) .. "\n")
end

function log.debug(fmt, ...)
    if log.verbose then log.write(fmt, ...) end
end

return log
