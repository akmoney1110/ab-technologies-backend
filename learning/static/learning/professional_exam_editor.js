document.addEventListener("DOMContentLoaded", () => {
    const source = document.querySelector("#id_questions");
    const course = document.querySelector("#id_course");
    const moduleData = document.querySelector("#fta-exam-module-data");

    if (!source || !course || !moduleData) return;
    if (source.disabled || source.readOnly) return;

    const modules = JSON.parse(moduleData.dataset.modules || "[]");

    let bank;

    try {
        bank = JSON.parse(source.value || "[]");
        if (!Array.isArray(bank)) throw new Error("Invalid bank");
    } catch {
        return;
    }

    const el = (tag, cls, value) => {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (value !== undefined) node.textContent = value;
        return node;
    };

    const button = (label, fn, cls = "") => {
        const node = el("button", `fta-exam-btn ${cls}`, label);
        node.type = "button";
        node.addEventListener("click", fn);
        return node;
    };

    const input = (value, handler, type = "text") => {
        const node = el("input", "fta-exam-input");
        node.type = type;
        node.value = value ?? "";
        node.addEventListener("input", () => handler(node.value));
        return node;
    };

    const field = (label, control) => {
        const wrap = el("div", "fta-exam-field");
        wrap.append(el("label", "", label), control);
        return wrap;
    };

    const studio = el("div", "fta-exam-studio");
    const toolbar = el("div", "fta-exam-toolbar");
    const stats = el("div", "fta-exam-stats");
    const cards = el("div", "fta-exam-cards");

    source.before(studio);

    const jsonPanel = el("details", "fta-exam-json");
    jsonPanel.append(el("summary", "", "Advanced JSON import / export"));

    source.before(jsonPanel);
    jsonPanel.append(source);

    const sync = () => {
        source.value = JSON.stringify(bank, null, 2);

        const selectedModules = modules.filter(
            m => String(m.course_id) === course.value
        );

        const covered = new Set(
            bank.map(q => q.module_id)
        );

        const count = selectedModules.filter(
            m => covered.has(m.id)
        ).length;

        stats.textContent =
            `${bank.length} questions · ` +
            `${count}/${selectedModules.length} modules covered`;
    };

    const createQuestion = () => {
        if (!course.value) {
            alert("Select a professional programme first.");
            return;
        }

        const available = modules.filter(
            m => String(m.course_id) === course.value
        );

        if (!available.length) {
            alert("This programme has no curriculum modules.");
            return;
        }

        bank.push({
            id: crypto.randomUUID(),
            module_id: available[0].id,
            prompt: "",
            type: "SINGLE",
            points: 1,
            options: [
                { id: 1, text: "" },
                { id: 2, text: "" },
                { id: 3, text: "" },
                { id: 4, text: "" }
            ],
            correct_ids: []
        });

        render();
        cards.lastElementChild?.scrollIntoView({
            behavior: "smooth",
            block: "center"
        });
    };

    const render = () => {
        cards.replaceChildren();

        bank.forEach((q, index) => {
            const card = el("div", "fta-exam-card");
            const header = el("div", "fta-exam-card-header");

            header.append(
                el("strong", "", `Question ${index + 1}`),
                button("Remove", () => {
                    if (!confirm("Remove this question?")) return;
                    bank.splice(index, 1);
                    render();
                }, "danger")
            );

            const moduleSelect = el("select", "fta-exam-input");

            const placeholder = el("option", "", "Select module");
            placeholder.value = "";
            moduleSelect.append(placeholder);

            modules.filter(
                m => String(m.course_id) === course.value
            ).forEach(m => {
                const option = el(
                    "option", "", `${m.order}. ${m.title}`
                );

                option.value = m.id;
                moduleSelect.append(option);
            });

            moduleSelect.value = q.module_id;

            moduleSelect.addEventListener("change", () => {
                q.module_id = Number(moduleSelect.value);
                sync();
            });

            const typeSelect = el("select", "fta-exam-input");

            [
                ["SINGLE", "Single answer"],
                ["MULTIPLE", "Multiple answers"],
                ["TRUE_FALSE", "True / False"]
            ].forEach(([value, label]) => {
                const option = el("option", "", label);
                option.value = value;
                typeSelect.append(option);
            });

            typeSelect.value = q.type;

            typeSelect.addEventListener("change", () => {
                if (
                    typeSelect.value === "TRUE_FALSE" &&
                    !confirm("Replace existing options with True and False?")
                ) {
                    typeSelect.value = q.type;
                    return;
                }

                q.type = typeSelect.value;
                q.correct_ids = [];

                if (q.type === "TRUE_FALSE") {
                    q.options = [
                        { id: 1, text: "True" },
                        { id: 2, text: "False" }
                    ];
                }

                render();
            });

            const points = input(q.points, value => {
                q.points = Number(value);
                sync();
            }, "number");

            points.min = 1;
            points.max = 100;

            const prompt = el("textarea", "fta-exam-input");
            prompt.rows = 3;
            prompt.value = q.prompt;

            prompt.addEventListener("input", () => {
                q.prompt = prompt.value;
                sync();
            });

            const settings = el("div", "fta-exam-settings");

            settings.append(
                field("Question type", typeSelect),
                field("Points", points)
            );

            const options = el("div", "fta-exam-options");

            q.options.forEach(option => {
                const row = el("div", "fta-exam-option");

                const correct = el("input");
                correct.type = q.type === "MULTIPLE"
                    ? "checkbox"
                    : "radio";

                correct.name = `fta-correct-${index}`;
                correct.checked = q.correct_ids.includes(option.id);
                correct.title = "Mark as correct answer";

                correct.addEventListener("change", () => {
                    if (q.type === "MULTIPLE") {
                        q.correct_ids = correct.checked
                            ? [...new Set([...q.correct_ids, option.id])]
                            : q.correct_ids.filter(id => id !== option.id);
                    } else {
                        q.correct_ids = [option.id];
                    }

                    sync();
                });

                const answer = input(option.text, value => {
                    option.text = value;
                    sync();
                });

                answer.placeholder = "Answer option";
                answer.readOnly = q.type === "TRUE_FALSE";

                row.append(correct, answer);

                if (q.type !== "TRUE_FALSE") {
                    row.append(button("×", () => {
                        if (q.options.length <= 2) {
                            alert("At least two options are required.");
                            return;
                        }

                        q.options = q.options.filter(
                            item => item.id !== option.id
                        );

                        q.correct_ids = q.correct_ids.filter(
                            id => id !== option.id
                        );

                        render();
                    }, "danger"));
                }

                options.append(row);
            });

            card.append(
                header,
                field("Curriculum module", moduleSelect),
                settings,
                field("Question prompt", prompt),
                el("label", "", "Select the correct answer(s)"),
                options
            );

            if (q.type !== "TRUE_FALSE") {
                card.append(button("+ Add option", () => {
                    if (q.options.length >= 10) {
                        alert("Maximum 10 answer options.");
                        return;
                    }

                    const nextId = Math.max(
                        0, ...q.options.map(o => o.id)
                    ) + 1;

                    q.options.push({
                        id: nextId,
                        text: ""
                    });

                    render();
                }));
            }

            cards.append(card);
        });

        sync();
    };

    toolbar.append(
        el("strong", "", "Professional Question Bank"),
        button("+ Add question", createQuestion, "primary")
    );

    const importButton = button("Apply JSON to editor", () => {
        try {
            const imported = JSON.parse(source.value);

            if (!Array.isArray(imported)) {
                throw new Error("Question bank must be a list.");
            }

            imported.forEach(q => {
                if (
                    typeof q.id !== "string" ||
                    typeof q.prompt !== "string" ||
                    !Array.isArray(q.options) ||
                    !Array.isArray(q.correct_ids)
                ) {
                    throw new Error("Invalid question structure.");
                }
            });

            bank = imported;
            render();

            alert("Question bank imported into the editor.");
        } catch (error) {
            alert(error.message);
        }
    });

    jsonPanel.append(importButton);

    studio.append(toolbar, stats, cards);

    course.addEventListener("change", render);

    render();
});
