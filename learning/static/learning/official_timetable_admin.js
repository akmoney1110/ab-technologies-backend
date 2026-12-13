document.addEventListener("DOMContentLoaded", () => {

    const programme = document.getElementById("id_programme");
    const level = document.getElementById("id_level");
    const term = document.getElementById("id_term_number");
    const subject = document.getElementById("id_subject");
    const course = document.getElementById("id_course");
    const teacher = document.getElementById("id_teacher");
    const start = document.getElementById("id_start_time");
    const end = document.getElementById("id_end_time");

    if (!programme || !level || !term ||
        !subject || !course || !teacher) return;

    let controller;

    const warning = document.createElement("div");

    warning.style.cssText = `
        margin-top: 10px;
        padding: 12px;
        border-radius: 6px;
        background: #fff4dc;
        color: #805d18;
        font-size: 12px;
        display: none;
    `;

    teacher.parentElement.appendChild(warning);

    function showWarning(message) {
        warning.textContent = message;
        warning.style.display = message ? "block" : "none";
    }

    function visible(element, show) {

        const row = element.closest(".form-row");

        if (row) {
            row.style.display = show ? "" : "none";
        }

        element.disabled = !show;
    }

    function populate(element, items, placeholder, previous) {

        element.replaceChildren(
            new Option(placeholder, "")
        );

        for (const item of items) {
            element.add(
                new Option(item.name, String(item.id))
            );
        }

        if (items.some(
            item => String(item.id) === String(previous)
        )) {
            element.value = String(previous);

        } else if (items.length === 1) {
            element.value = String(items[0].id);
        }
    }

    function updateVisibility() {

        const academic = programme.value === "ACADEMIC";

        visible(level, academic);
        visible(term, academic);
        visible(subject, academic);
        visible(course, !academic);
    }

    async function refresh() {

        if (controller) controller.abort();

        controller = new AbortController();

        const signal = controller.signal;

        const previous = {
            term: term.value,
            subject: subject.value,
            teacher: teacher.value,
        };

        updateVisibility();

        teacher.disabled = true;
        subject.disabled = true;
        term.disabled = true;

        showWarning("Retrieving teaching assignments...");

        try {

            const url = new URL(
                programme.dataset.optionsUrl,
                window.location.origin
            );

            url.search = new URLSearchParams({
                programme: programme.value,
                level: level.value,
                term: term.value,
                course: course.value,
            });

            const response = await fetch(url, {
                credentials: "same-origin",
                signal,
                cache: "no-store",
            });

            if (!response.ok) {
                throw new Error("Unable to retrieve options.");
            }

            const data = await response.json();

            if (signal.aborted) return;

            if (programme.value === "ACADEMIC") {

                populate(
                    term,
                    data.terms,
                    "Select term",
                    previous.term
                );

                if (term.value !== previous.term && term.value) {
                    return refresh();
                }

                populate(
                    subject,
                    data.subjects,
                    "Select subject",
                    previous.subject
                );
            }

            populate(
                teacher,
                data.teachers,
                "Select authorized teacher",
                previous.teacher
            );

            updateVisibility();
            teacher.disabled = false;

            const ready =
                programme.value === "ACADEMIC"
                    ? level.value && term.value
                    : course.value;

            if (ready && !data.teachers.length) {

                showWarning(
                    "No active authorized teacher is assigned. " +
                    "Create the teaching appointment before publishing."
                );

            } else {

                showWarning("");
            }

        } catch (error) {

            if (error.name === "AbortError") return;

            teacher.replaceChildren(
                new Option("Unable to load teachers", "")
            );

            subject.replaceChildren(
                new Option("Unable to load subjects", "")
            );

            updateVisibility();

            showWarning(
                "Unable to retrieve timetable options. Please reload."
            );
        }
    }

    programme.addEventListener("change", () => {
        teacher.value = "";
        subject.value = "";
        refresh();
    });

    level.addEventListener("change", () => {
        term.value = "";
        subject.value = "";
        teacher.value = "";
        refresh();
    });

    term.addEventListener("change", () => {
        subject.value = "";
        teacher.value = "";
        refresh();
    });

    course.addEventListener("change", () => {
        teacher.value = "";
        refresh();
    });

    if (start && end) {

        const duration = document.createElement("div");

        duration.style.cssText =
            "margin-top:8px;font-size:12px;font-weight:600;";

        end.parentElement.appendChild(duration);

        function minutes(value) {

            const parts = value.split(":").map(Number);

            return parts.length >= 2
                ? parts[0] * 60 + parts[1]
                : NaN;
        }

        function calculateDuration() {

            const difference =
                minutes(end.value) - minutes(start.value);

            duration.textContent =
                difference > 0
                    ? `Classroom duration: ${difference} minutes`
                    : "End time must be after start time.";

            duration.style.color =
                difference > 0 ? "#27804c" : "#b42318";
        }

        start.addEventListener("change", calculateDuration);
        end.addEventListener("change", calculateDuration);

        calculateDuration();
    }

    refresh();
});
