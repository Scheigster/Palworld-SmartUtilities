local log = { verbose = false }

function log.write(fmt, ...)
    print("[SmartUtilities] " .. fmt:format(...) .. "\n")
end

function log.debug(fmt, ...)
    if log.verbose then
        log.write(fmt, ...)
    end
end

-- Returns nothing unless verbose, so mount_time stays silent.
function log.clock()
    return log.verbose and os.clock() or nil
end

function log.mount_time(stage, started, finished)
    if started then
        log.write("Mount timing %s=%.0f ms", stage, ((finished or os.clock()) - started) * 1000)
    end
end

return log
