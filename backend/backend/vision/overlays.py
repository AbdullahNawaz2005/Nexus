"""OpenCV overlays in annotated output coordinates."""

def draw_traffic(cv2, image, regions, sample, sampled_at, *, fresh):
    height, width = image.shape[:2]
    if min(width, height) < 80:
        return

    def pixels(point):
        return tuple(round(p * (size - 1)) for p, size in zip(point, (width, height)))

    scale = min(1.5, max(0.45, min(height / 850, width / 1100)))
    step = round(36 * scale)
    pen = max(1, round(scale * 2))

    def text(label, x, y):
        cv2.putText(image, label, (x, y), 0, scale, (0, 0, 0), pen + 2, cv2.LINE_AA)
        cv2.putText(image, label, (x, y), 0, scale, (255, 255, 255), pen, cv2.LINE_AA)

    for name, region in regions.items():
        polygon = list(map(pixels, region["polygon"]))
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            cv2.line(image, a, b, (220, 220, 100), pen, cv2.LINE_AA)
        for key, color in (("counting_line", (255, 200, 70)), ("stop_line", (60, 190, 255))):
            a, b = map(pixels, region[key])
            cv2.line(image, a, b, color, pen + 1, cv2.LINE_AA)
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = (dx * dx + dy * dy) ** 0.5
            if length:
                center = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
                arrow = max(12, 24 * scale)
                target = (round(center[0] - dy / length * arrow), round(center[1] + dx / length * arrow))
                cv2.arrowedLine(image, center, target, color, pen + 1, cv2.LINE_AA, tipLength=0.4)
                text("Count" if key == "counting_line" else "Stop", min(a[0], width - 48), max(step, a[1] - 3))
        x, y = polygon[0]
        text(name, min(x, width - 48), max(15, y))

    if sample is None:
        text("Measurements unavailable", 8, 44)
        return
    text(f"Sample {sampled_at:.2f}s  |  Count / queue / stopped / wait (veh-s)", 8, 44)
    if fresh:
        for vehicle in sample["vehicles"]:
            point = pixels(vehicle["ground_point"])
            cv2.circle(image, point, pen + 3, (0, 0, 0), -1, cv2.LINE_AA)
            color = (60, 190, 255) if vehicle["queued"] else (255, 255, 255)
            cv2.circle(image, point, pen + 1, color, -1, cv2.LINE_AA)
    for row, (name, metrics) in enumerate(sample["approaches"].items(), 1):
        if not metrics["observed_tracks"]:
            text(f"{name}: no observed tracks", 8, 44 + step * row)
            continue
        text(
            f"{name}: {metrics['inbound_count']} / {metrics['queued_vehicles']} / "
            f"{metrics['stopped_vehicles']} / {metrics['waiting_vehicle_seconds']:.1f}",
            8, 44 + step * row,
        )
