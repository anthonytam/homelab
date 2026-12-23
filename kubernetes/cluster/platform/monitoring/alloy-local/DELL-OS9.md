# Dell OS9 switch monitoring

The Dell S4810 at **10.200.200.202** runs OS9 **9.14(1.14)**. Its current
switch hostname is `Dell`; no DNS name is assumed. Alloy polls UDP 161 every
60 seconds using the `dell_s4810_v3` SOPS auth profile. Metrics use
`host="10.200.200.202"`, `device_type="dell_os9"`, `site="thebridge"` and
`job="integrations/snmp"`.

## Switch setup

The following configuration was applied and saved to startup configuration.
Replace the placeholders with the credentials encrypted in the SOPS profile;
never commit the plaintext values. OS9 uses numeric `3` in SNMP group/user
commands. SHA authentication and AES128-CFB privacy match Alloy's SHA/AES
`authPriv` profile. The group has a read view and no write view.

```text
configure terminal
snmp-server view alloy-read 1.3.6.1.2.1 included
snmp-server group alloy-ro 3 priv read alloy-read
snmp-server user alloy alloy-ro 3 auth sha AUTH_PASSPHRASE priv aes128 PRIV_PASSPHRASE
logging version 1
logging 10.200.12.12 tcp 1514
logging trap informational
end
copy running-config startup-config
```

Confirm the save prompt with `yes`. Existing SNMP communities and other
monitoring access were retained. No SNMP trap destination is required.

The collector's standard RFC5424 TCP listener accepts OS9 `logging version 1`
messages on external port 1514. Messages retain switch timestamps; the
observed messages include UTC offsets. The inbound telemetry VIP is not a
fixed source address for outbound SNMP polling. Allow UDP 161 from actual
cluster egress addresses and TCP 1514 from the switch to 10.200.12.12.

## Coverage and verification

The `system,if_mib` modules collect identity, uptime and interface state,
traffic, speeds, errors and discards. An authenticated check returned system
identity and 76 interface status/64-bit traffic entries, including logical
and management interfaces. This is not a count of physical ports. Vendor
hardware sensors, CPU, memory, fan and PSU monitoring are not configured.

Live scheduled polling was verified with `up == 1`, and fresh switch events
were verified in Loki. The syslog hostname is `Dell`, while the metric host
label uses the management IP for unique identification.

```promql
up{site="thebridge", job="integrations/snmp", instance="10.200.200.202:161"}
ifHCInOctets{site="thebridge", host="10.200.200.202"}
```

```logql
{site="thebridge", source="syslog", source_ip="10.200.200.202"}
```

Reference: [Dell S4810 OS9 9.14.1 configuration guide](https://dl.dell.com/manuals/all-products/esuprt_networking_int/esuprt_networking_operating_systems/dell-emc-os-9_white-papers18_en-us.pdf).
