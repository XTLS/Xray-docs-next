# Direct

Direct (formerly `freedom`) is an outbound protocol that usually handles the final leg of a connection. It receives TCP or UDP traffic from upstream and connects directly to the destination to send and receive data.

The former Blackhole outbound is now part of Direct. You can use `firewall` to block all traffic. See [Blackhole](#blackhole).

::: warning
This outbound has a default safety policy in server-side and reverse-proxy scenarios, which may block some targets. See `firewall` below for how to allow them.
:::

## OutboundConfigurationObject

`OutboundConfigurationObject` corresponds to the `settings` item in [`OutboundObject`](../outbound.md).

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
Direct's target domain resolution strategy is controlled by [sockopt.domainStrategy](../transports/sockopt.md#sockoptobject).
:::

> `redirect`: address_port

Direct rewrites the connection's current destination address and port to those specified in `redirect`.

The value is a string, e.g., `"127.0.0.1:80"`, `":1234"`.

When the address is not specified, e.g., `":443"`, Direct will not modify the original destination address.
When the port is `0`, e.g., `"xray.com:0"`, Direct will not modify the original port.

> `userLevel`: number

User level. Connections will use the [Local Policy](../policy.md#levelpolicyobject) corresponding to this user level.

The value of `userLevel` corresponds to the value of `level` in [policy](../policy.md#policyobject). If not specified, it defaults to 0.

> `firewall`: \[ [FirewallRuleObject](#firewallruleobject) \]

Direct checks the destination before dialing. For domain names it also checks the actual remote IP after connecting. If you set `redirect`, the rules apply to the rewritten destination. The first matching rule wins at each check. Direct also checks individual UDP packets in both directions. A packet blocked at this stage is silently dropped without applying `delay`, `logLevel`, or `reply`.

::: details When the target is a domain name
When the target is a domain name and rules need to be applied, Direct resolves it according to `sockopt.domainStrategy` before dialing, then checks every returned IP against the rules in order. If any IP is blocked, the entire request is blocked.

After dialing succeeds, Direct checks the actual remote IP of the connection against the rules again. Therefore, if resolution before dialing fails or the two resolutions return different results, TCP handshake packets may still be sent before the connection enters the blackhole state.

Each UDP packet addressed to a domain name also triggers domain resolution when sent. However, the per-packet check only matches the destination IP selected for that packet against the rules in order to decide whether to block it; it does not check every IP returned by resolution.
:::

::: tip
If `sockopt.dialerProxy` is configured for this outbound, Direct is no longer the final outbound, so it does not apply `firewall` or the default safety policy described below.
:::

::: warning
There is a default fallback safety policy for server-side and reverse-proxy scenarios:

If no explicit rule matches, Direct blocks all destinations for traffic from the VLESS reverse proxy. For traffic from `VLESS`, `VMess`, `Trojan`, `Shadowsocks`, `Hysteria`, `WireGuard`, or `MASQUE` inbounds, Direct blocks private and reserved IP ranges. It allows all other traffic.

If the server needs to allow clients to access some internal services, explicitly configure `allow` rules and limit them to the necessary `network`, `ip`, and `port` whenever possible.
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

All matching conditions in a rule are combined with AND logic. If a condition is omitted, that condition is not restricted.

> `action`: "allow" | "block"

Defines the action to take when the rule matches.

- `allow`: Allows the target.
- `block`: Blocks the target.

> `network`: "tcp" | "udp" | "tcp,udp"

Matches the network type. The rule takes effect when the connection method matches. It can also be written as a string array, such as `["tcp", "udp"]`. If omitted, all networks are matched.

> `port`: number | string

Target port range. The syntax is the same as [`port` in routing rules](../routing.md#ruleobject). If omitted, all ports are matched.

> `ip`: \[string\]

An array where each item represents an IP range. The rule takes effect when an item matches the target IP. The syntax is the same as [`ip` in routing rules](../routing.md#ruleobject). If omitted, all IPs are matched.

The next three fields apply only to `"action": "block"`. Using them in an `allow` rule causes a configuration error.

> `delay`: number | string

How long Direct discards incoming data before closing a blocked connection, in seconds. Use a fixed value such as `30` or a range such as `"30-90"` (the default, chosen at random). Set `0` to skip the delay.

> `logLevel`: "none" | "debug" | "info" | "warning" | "error"

Log level for connections blocked by this rule. Defaults to `info`. Use `none` to suppress these messages.

> `reply`: [ReplyObject](#replyobject)

Sends a single reply to the client when a connection is blocked. By default no reply is sent. After sending a nonempty reply, Direct waits one extra second before starting `delay`.

### ReplyObject

```json
{
  "type": "custom",
  "customResponseData": ""
}
```

> `type`: "none" | "http" | "custom"

- `none` (default) sends no reply.
- `http` returns HTTP 403 Forbidden.
- `custom` sends the bytes decoded from `customResponseData`.

> `customResponseData`: string

Used only when `type` is `custom`. The response data must be Base64-encoded.

## Blackhole

If the first rule in `firewall` is an unconditional `block` rule (with `network`, `port`, and `ip` omitted), Direct drops all traffic sent to this outbound without resolving the destination domain name or connecting to the destination server.

For example, add the following outbound to `outbounds` and set `"outboundTag": "block"` in the [routing rules](../routing.md#ruleobject) that match the traffic you want to block.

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

This example reproduces the default behavior of the former `blackhole` outbound. It closes the connection immediately without sending a reply or logging the block. To return HTTP 403, add `"reply": { "type": "http" }` to the firewall rule above.

The legacy settings `"protocol": "blackhole"` and `"protocol": "block"` are deprecated. Xray automatically converts them to the Direct configuration shown above and maps `settings.response` to the rule's [`reply`](#replyobject) field.

::: warning
Do not set `sockopt.dialerProxy` for this outbound. Doing so disables `firewall`.
:::
