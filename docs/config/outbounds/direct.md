# Direct

Direct（旧称 `freedom`）是一个直连出站协议，通常也是流量的终结点：它接收上游传来的 TCP 或 UDP 流量，并直接向最终目标地址发起连接、收发数据。

也可以通过 `firewall` 阻止所有流量（曾经的 Blackhole出站已被并入至此），详见 [Blackhole（黑洞）](#blackhole)。

::: warning
该出站在服务器端和反向代理端存在默认安全策略，可能会阻止一些目标，放行方式见下文 `firewall`。
:::

## OutboundConfigurationObject

`OutboundConfigurationObject` 对应 [`OutboundObject`](../outbound.md) 中的 `settings` 项。

```json
{
  "outbounds": [
    {
      // ...
      "protocol": "direct",
      // [!field focus]
      "settings": {
        "redirect": "127.0.0.1:3366",
        "userLevel": 0,
        "firewall": [
          {
            "action": "block",
            "network": "tcp",
            "port": "22,25,465,587"
          },
          {
            "action": "block",
            "ip": ["geoip:cn"]
          }
        ]
      }
    }
  ]
}
```

::: tip
Direct 的目标域名解析策略由 [sockopt.domainStrategy](../transports/sockopt.md#sockoptobject) 控制。
:::

> `redirect`: address_port

Direct 会将连接的当前目标地址和端口改写为 `redirect` 中指定的地址和端口。

其值为一个字符串，样例：`"127.0.0.1:80"`、`":1234"`。

当地址不指定时，如 `":443"`，Direct 不会修改原先的目标地址。
当端口为 `0` 时，如 `"xray.com:0"`，Direct 不会修改原先的端口。

> `userLevel`: number

用户等级，连接会使用这个用户等级对应的 [本地策略](../policy.md#levelpolicyobject)。

userLevel 的值, 对应 [policy](../policy.md#policyobject) 中 `level` 的值。如不指定，默认为 0。

> `firewall`: \[ [FirewallRuleObject](#firewallruleobject) \]

Direct 在拨号前检查目标地址，目标为域名时还会在拨号后检查实际连接的 IP。配置了 `redirect` 时，检查的是改写后的目标。每次检查都按顺序使用第一条匹配的规则。UDP 收发时还会逐包检查，命中阻止规则的单个数据包会被直接丢弃，不触发 `delay`、`logLevel` 或 `reply`。

::: details 目标为域名？
目标为域名且需要执行规则时，Direct 会在拨号前按照 `sockopt.domainStrategy` 解析域名，然后对返回的所有 IP 分别按规则顺序匹配；只要其中一个 IP 被阻止，就会阻止整个请求。

拨号成功后，Direct 还会按规则再次检查实际连接的远端 IP。因此，拨号前解析失败或两次解析结果不一致时，仍可能在黑洞前发出 TCP 握手报文。

每个目标为域名的 UDP 数据包在发送时还会解析域名，但逐包检查只对本次选中的目标 IP 按规则顺序匹配并决定是否拦截，不会检查解析返回的所有 IP。
:::

::: tip
若此出站配置了 `sockopt.dialerProxy`，Direct 就不再是最终出站，因此不会执行 `firewall` 或下述默认安全策略。
:::

::: warning
服务器端和反向代理端存在默认兜底安全策略：

若未命中任何显式规则，则使用内置兜底规则：来自 VLESS 反向代理的流量默认阻止所有目标；来自 `VLESS`、`VMess`、`Trojan`、`Shadowsocks`、`Hysteria`、`WireGuard` 或 `MASQUE` 入站的流量默认阻止私有及保留 IP；其它流量默认全部放行。

若服务器端需要允许客户端访问某些内网服务，应显式配置 `allow` 规则，并尽量只放行必要的 `network`、`ip` 和 `port`。
:::

### FirewallRuleObject

```json
{
  "action": "block",
  "network": "tcp,udp",
  "port": "53,443",
  "ip": ["10.0.0.0/8", "2001:db8::/32"],
  "delay": "30-90",
  "logLevel": "info",
  "reply": {
    "type": "none"
  }
}
```

规则中的各匹配条件为与关系；省略某个条件时，表示对此条件不作限制。

> `action`: "allow" | "block"

定义规则命中后的动作。

- `allow`: 放行目标。
- `block`: 阻止目标。

> `network`: "tcp" | "udp" | "tcp,udp"

匹配网络类型。当连接方式是指定方式时，此规则生效。也可以写成字符串数组，如 `["tcp", "udp"]`。省略时匹配所有网络。

> `port`: number | string

目标端口范围，写法与 [路由规则中的 `port`](../routing.md#ruleobject) 一致。省略时匹配所有端口。

> `ip`: \[ string \]

一个数组，数组内每一项代表一个 IP 范围。当某一项匹配目标 IP 时，此规则生效。写法与 [路由规则中的 `ip`](../routing.md#ruleobject) 一致。省略时匹配所有 IP。

以下三个字段仅适用于 `"action": "block"`，在 `allow` 规则中设置会导致配置报错。

> `delay`: number | string

阻止连接后，Direct 丢弃传入的数据，最多等待指定秒数后关闭连接。可填固定值（如 `30`）或范围（如 `"30-90"`，默认在此范围内随机选取）。填 `0` 表示不等待。

> `logLevel`: "none" | "debug" | "info" | "warning" | "error"

此规则阻止连接时的日志级别，默认为 `info`。`none` 表示不记录此规则的阻止日志。

> `reply`: [ReplyObject](#replyobject)

连接被阻止时向客户端发送一次响应。默认不响应。发送非空响应后，Direct 会额外等待 1 秒，再开始计算 `delay`。

### ReplyObject

```json
{
  "type": "custom",
  "customResponseData": ""
}
```

> `type`: "none" | "http" | "custom"

- `none`（默认）：不响应。
- `http`：返回 HTTP 403 Forbidden。
- `custom`：返回 `customResponseData` 解码后的原始字节。

> `customResponseData`: string

仅在 `type` 为 `custom` 时使用。格式为 Base64 编码后的数据。

## Blackhole

将 `firewall` 的第一条规则设为无条件的 `block`（省略 `network`、`port` 和 `ip`），Direct 就会丢弃发往此出站的所有流量，不会解析目标域名或连接目标服务器。

例如，在 `outbounds` 中添加以下出站，并在需要阻止流量的 [路由规则](../routing.md#ruleobject) 中设置 `"outboundTag": "block"`。

```json
{
  "tag": "block",
  "protocol": "direct",
  "settings": {
    "firewall": [
      {
        "action": "block",
        "delay": 0,
        "logLevel": "none"
      }
    ]
  }
}
```

上例与原 `blackhole` 出站的默认行为一致，直接关闭连接，不发送响应，也不记录阻止日志。若要返回 HTTP 403，可在上述规则中添加 `"reply": { "type": "http" }`。

旧配置中的 `"protocol": "blackhole"` 和 `"protocol": "block"` 已弃用。Xray 会自动将其转换为上述 Direct 配置，并将原来的 `settings.response` 转换为该规则的 [`reply`](#replyobject)。

::: warning
不要为此出站配置 `sockopt.dialerProxy`，否则 `firewall` 不会生效。
:::
