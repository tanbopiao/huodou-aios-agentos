-- zrcode 访客门禁校验（20261225）：cosocket 直连 8015 /check，2xx 放行，否则 302 挑战页
local ck = ngx.var.http_cookie or ""
ck = ck:gsub("[\r\n]", "")
local sock = ngx.socket.tcp()
sock:settimeout(3000)
local ok, err = sock:connect("127.0.0.1", 8015)
if not ok then
    ngx.log(ngx.ERR, "zrcode-gate connect fail: ", err or "unknown")
    return ngx.redirect("/gate")
end
local req = "GET /check HTTP/1.0\r\nHost: zrcode.huodouai.com\r\nCookie: " .. ck .. "\r\n\r\n"
local sent = sock:send(req)
if not sent then
    sock:close()
    return ngx.redirect("/gate")
end
local line = sock:receive("*l")
sock:close()
local status = tonumber(line and line:match("HTTP/%d%.%d%s+(%d+)") or nil)
if not status or status < 200 or status > 299 then
    return ngx.redirect("/gate")
end
