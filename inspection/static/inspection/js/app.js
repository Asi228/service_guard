(() => {
    const body = document.body;

    document.querySelectorAll("[data-sidebar-toggle]").forEach((button) => {
        button.addEventListener("click", () => body.classList.toggle("sidebar-open"));
    });

    document.querySelectorAll("[data-dismiss-message]").forEach((button) => {
        button.addEventListener("click", () => button.closest(".message")?.remove());
    });

    window.setTimeout(() => {
        document.querySelectorAll(".message").forEach((message) => {
            message.style.opacity = "0";
            message.style.transform = "translateY(-6px)";
            message.style.transition = ".2s ease";
            window.setTimeout(() => message.remove(), 220);
        });
    }, 5200);

    const canvas = document.getElementById("healthTrendChart");
    const dataNode = document.getElementById("trend-data");
    if (!canvas || !dataNode) return;

    const values = JSON.parse(dataNode.textContent || "[]");
    const context = canvas.getContext("2d");
    const ratio = window.devicePixelRatio || 1;

    const draw = () => {
        const rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        canvas.width = Math.floor(rect.width * ratio);
        canvas.height = Math.floor(rect.height * ratio);
        context.setTransform(ratio, 0, 0, ratio, 0, 0);
        context.clearRect(0, 0, rect.width, rect.height);

        const padding = { top: 20, right: 20, bottom: 35, left: 38 };
        const width = rect.width - padding.left - padding.right;
        const height = rect.height - padding.top - padding.bottom;
        const maxTotal = Math.max(1, ...values.map((item) => item.total));

        context.font = "12px Segoe UI, PingFang SC, sans-serif";
        context.textAlign = "right";
        context.textBaseline = "middle";
        for (let step = 0; step <= 4; step += 1) {
            const rate = step * 25;
            const y = padding.top + height - (rate / 100) * height;
            context.strokeStyle = "#e9edf5";
            context.lineWidth = 1;
            context.beginPath();
            context.moveTo(padding.left, y);
            context.lineTo(padding.left + width, y);
            context.stroke();
            context.fillStyle = "#8b95a7";
            context.fillText(`${rate}%`, padding.left - 8, y);
        }

        const stepX = values.length > 1 ? width / (values.length - 1) : width;
        values.forEach((item, index) => {
            const x = padding.left + index * stepX;
            const barHeight = Math.max(3, (item.total / maxTotal) * height * .34);
            context.fillStyle = "rgba(99, 91, 255, .10)";
            context.beginPath();
            context.roundRect(x - 8, padding.top + height - barHeight, 16, barHeight, 5);
            context.fill();
            context.fillStyle = "#7c8799";
            context.textAlign = "center";
            context.textBaseline = "top";
            context.fillText(item.label, x, padding.top + height + 12);
        });

        const points = values.map((item, index) => ({
            x: padding.left + index * stepX,
            y: padding.top + height - (item.rate / 100) * height,
        }));

        if (points.length) {
            const gradient = context.createLinearGradient(0, padding.top, 0, padding.top + height);
            gradient.addColorStop(0, "rgba(99, 91, 255, .24)");
            gradient.addColorStop(1, "rgba(99, 91, 255, 0)");
            context.beginPath();
            context.moveTo(points[0].x, padding.top + height);
            points.forEach((point) => context.lineTo(point.x, point.y));
            context.lineTo(points.at(-1).x, padding.top + height);
            context.closePath();
            context.fillStyle = gradient;
            context.fill();

            context.beginPath();
            points.forEach((point, index) => index ? context.lineTo(point.x, point.y) : context.moveTo(point.x, point.y));
            context.strokeStyle = "#635bff";
            context.lineWidth = 2.5;
            context.stroke();

            points.forEach((point) => {
                context.beginPath();
                context.arc(point.x, point.y, 4, 0, Math.PI * 2);
                context.fillStyle = "#fff";
                context.fill();
                context.strokeStyle = "#635bff";
                context.lineWidth = 2.5;
                context.stroke();
            });
        }
    };

    draw();
    window.addEventListener("resize", draw);
})();
