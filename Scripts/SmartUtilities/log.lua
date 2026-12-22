local log = { verbose = false }

function log.write(fmt, ...)
    print("[SmartUtilities] " .. fmt:format(...) .. "\n")
end

function log.debug(fmt, ...)
    if log.verbose then
        log.write(fmt, ...)
    end
end

return log
