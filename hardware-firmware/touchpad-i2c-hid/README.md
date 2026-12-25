# Touchpad I2C-HID boot patch

Recover the Framework 16 touchpad when it fails to initialize early in boot. This is part of the [Hardware and Firmware](../README.md) module.

## What was observed

The internal touchpad is a PIXA3854 I2C-HID device (`0018:093A:0274`) on the AMD I2C controller `AMDI0010:03`, handled by `i2c_hid_acpi` and `hid-multitouch`. On the Dec 25, 2026 18:19 boot (the first boot after enabling the display patch), the touchpad was not recognized:

```text
i2c_hid_acpi i2c-PIXA3854:00: failed to fetch HID descriptor: -121
i2c_hid_acpi i2c-PIXA3854:00: Failed to fetch the HID Descriptor
```

`-121` is `EREMOTEIO`: the I2C transfer to read the HID descriptor failed while the touchpad was still coming up. No `PIXA3854:00 093A:0274 Touchpad` input device was created. After a restart at 18:21, the same kernel initialized it normally:

```text
input: PIXA3854:00 093A:0274 Touchpad as /devices/platform/AMDI0010:03/i2c-1/i2c-PIXA3854:00/0018:093A:0274.0002/input/input6
hid-multitouch 0018:093A:0274.0002: Returned feature report did not match the request
```

The `Returned feature report did not match the request` line appears on every successful probe, including on healthy boots, and is benign. This early-boot failure is a known Framework Laptop 16 / AMD I2C-HID issue ([Kernel Bugzilla 218836](https://bugzilla.kernel.org/show_bug.cgi?id=218836), [Framework issue #293](https://github.com/FrameworkComputer/SoftwareFirmwareIssueTracker/issues/293)). On Ubuntu 26.04 the driver is a module (`i2c_hid_acpi`) and is not in the initramfs, so the race happens when the kernel probes the device before it is ready.

## Diagnostics

```bash
bash hardware-firmware/touchpad-i2c-hid/fw16-touchpad-recover
bash hardware-firmware/fw16-driver-snapshot
```

The first command is read-only and checks four things: the `i2c-PIXA3854:00` device on the I2C bus, the `i2c_hid_acpi` binding, the `hid-multitouch` Touchpad input node, and `-121` descriptor/power errors in the current boot. It exits 0 only when the driver is bound and the Touchpad input node exists.

## Immediate recovery (no restart needed)

When the touchpad is missing, reprobing the I2C-HID driver re-runs the ACPI power-on and HID descriptor read:

```bash
sudo bash hardware-firmware/touchpad-i2c-hid/fw16-touchpad-recover --apply
```

Equivalent manual commands, if you prefer to run them directly:

```bash
echo -n 'i2c-PIXA3854:00' | sudo tee /sys/bus/i2c/drivers/i2c_hid_acpi/unbind
echo -n 'i2c-PIXA3854:00' | sudo tee /sys/bus/i2c/drivers/i2c_hid_acpi/bind
```

Keep a USB mouse or the keyboard handy: the touchpad drops for about two seconds during the rebind. If `i2c-PIXA3854:00` is absent from `/sys/bus/i2c/devices/`, the device did not enumerate on the I2C bus at all and a rebind will not help — a power cycle or hardware check is needed instead.

## Optional boot safety net

To retry the rebind automatically after boot, install the helper and enable the oneshot unit:

```bash
sudo install -m 0755 hardware-firmware/touchpad-i2c-hid/fw16-touchpad-recover \
  /usr/local/sbin/fw16-touchpad-recover
sudo install -m 0644 hardware-firmware/touchpad-i2c-hid/fw16-touchpad-recover.service \
  /etc/systemd/system/fw16-touchpad-recover.service
sudo systemctl daemon-reload
sudo systemctl enable fw16-touchpad-recover.service
```

The unit waits 10 seconds after boot, skips itself when `i2c-PIXA3854:00` is absent (`ConditionPathExists`), and exits immediately when the touchpad is already healthy. Otherwise the helper tries up to six unbind/bind cycles. It does not run on resume from sleep; for touchpad failures after suspend, use `--apply` or see the [Framework sleep recovery note](https://knowledgebase.frame.work/touchpad-stops-working-after-sleep-on-linux-after-the-system-wakes-from-sleep-S1OQX55Ux).

Verify and revert:

```bash
systemctl status fw16-touchpad-recover.service
sudo systemctl disable --now fw16-touchpad-recover.service
sudo rm /etc/systemd/system/fw16-touchpad-recover.service /usr/local/sbin/fw16-touchpad-recover
sudo systemctl daemon-reload
```
