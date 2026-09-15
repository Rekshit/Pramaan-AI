const API_URL = "http://127.0.0.1:8000";

document.addEventListener("DOMContentLoaded", () => {

    console.log(
        "Stored Gemini result:",
        localStorage.getItem("pramaanGeminiResult")
    );

    const savedResult = localStorage.getItem("pramaanGeminiResult");

    if (!savedResult) {
        renderNoResultState();
        document.getElementById("ask").addEventListener("click", askQuestion);
        setupVoice();
        return;
    }

    try {
        const data = JSON.parse(savedResult);

        if (!data || typeof data !== "object") {
            throw new Error("Stored Gemini result is not an object.");
        }

        renderResults(data);
    } catch (error) {
        console.error("Invalid stored Gemini result:", error);
        renderNoResultState();
    }

    document.getElementById("ask").addEventListener("click", askQuestion);

    setupVoice();
});

function renderNoResultState() {
    const fileNameEl = document.getElementById("fileName");
    if (fileNameEl) {
        const storedName = localStorage.getItem("pramaanContractName");
        fileNameEl.textContent = storedName || "No contract analysis found";
    }

    setText("summary", "No contract analysis found. Please upload a contract first.");
    setText("riskScore", 0);
    setText("riskLevel", "NO DATA");
    setText("riskDescription", "Upload a contract to generate a Gemini analysis.");
    document.getElementById("ring").style.background = "conic-gradient(#cbd5e1 0%, #e8edf5 0)";

    renderList("risks", []);
    renderList("obligations", []);
    renderList("clauses", []);
    renderList("financial", []);
    renderList("termination", []);
    renderList("liability", []);
    renderDeadlines([]);
    renderQuestions([]);
}


/* =========================================================
   DISPLAY GEMINI RESULTS
   ========================================================= */

function renderResults(data) {

    const storedContractName = localStorage.getItem("pramaanContractName");

    setText(
        "fileName",
        storedContractName ||
        data.file_name ||
        data.filename ||
        "Analyzed Contract"
    );

    setText(
        "summary",
        data.summary ||
        "No summary returned."
    );


    // -----------------------------
    // RISK SCORE
    // -----------------------------

    const score = Math.max(
        0,
        Math.min(
            100,
            Number(
                data.risk_score ??
                data.riskScore ??
                0
            )
        )
    );

    const level =
        data.risk_level ||
        data.riskLevel ||
        getRiskLevel(score);


    setText("riskScore", score);

    setText(
        "riskLevel",
        String(level).toUpperCase()
    );

    setText(
        "riskDescription",
        getRiskDescription(level)
    );


    // Risk circle
    document.getElementById("ring").style.background =
        `conic-gradient(
            ${getRiskColor(level)}
            ${score}%,
            #e8edf5 0
        )`;


    // -----------------------------
    // FINDINGS
    // -----------------------------

    renderList(
        "risks",
        data.risks
    );

    renderList(
        "obligations",
        data.obligations
    );

    renderList(
        "clauses",
        data.important_clauses ||
        data.importantClauses
    );

    renderList(
        "financial",
        data.financial_risks ||
        data.financialRisks
    );

    renderList(
        "termination",
        data.termination_risks ||
        data.terminationRisks
    );

    renderList(
        "liability",
        data.liability_risks ||
        data.liabilityRisks
    );


    // -----------------------------
    // DEADLINES
    // -----------------------------

    renderDeadlines(
        data.key_deadlines ||
        data.keyDeadlines
    );


    // -----------------------------
    // RECOMMENDED QUESTIONS
    // -----------------------------

    renderQuestions(
        data.recommended_questions ||
        data.recommendedQuestions
    );
}



/* =========================================================
   RENDER LIST
   ========================================================= */

function renderList(id, items) {

    const container = document.getElementById(id);

    container.innerHTML = "";

    if (
        !Array.isArray(items) ||
        items.length === 0
    ) {

        container.innerHTML =
            '<div class="empty">No specific findings returned.</div>';

        return;
    }


    items.forEach(item => {

        const div = document.createElement("div");

        div.className = "item";


        if (typeof item === "object") {

            div.textContent =
                item.title ||
                item.description ||
                item.text ||
                "Finding";

        } else {

            div.textContent = item;

        }


        container.appendChild(div);

    });
}



/* =========================================================
   DEADLINES
   ========================================================= */

function renderDeadlines(items) {

    const container =
        document.getElementById("deadlines");

    container.innerHTML = "";


    if (
        !Array.isArray(items) ||
        items.length === 0
    ) {

        container.innerHTML =
            `
            <div class="deadline">
                <div class="empty">
                    No important dates identified.
                </div>
            </div>
            `;

        return;
    }


    items.forEach(item => {

        const card =
            document.createElement("div");

        card.className = "deadline";


        if (typeof item === "object") {

            card.innerHTML = `
                <div class="date">
                    ${escapeHTML(item.date || "DATE")}
                </div>

                <h3>
                    ${escapeHTML(
                        item.title ||
                        "Important Date"
                    )}
                </h3>

                <p>
                    ${escapeHTML(
                        item.detail ||
                        item.description ||
                        ""
                    )}
                </p>
            `;

        } else {

            card.innerHTML = `
                <h3>
                    ${escapeHTML(item)}
                </h3>
            `;

        }


        container.appendChild(card);

    });
}



/* =========================================================
   RECOMMENDED QUESTIONS
   ========================================================= */

function renderQuestions(items) {

    const container =
        document.getElementById("questions");

    container.innerHTML = "";


    if (
        !Array.isArray(items) ||
        items.length === 0
    ) {

        container.innerHTML =
            `
            <div class="question">
                <div class="empty">
                    No recommended questions returned.
                </div>
            </div>
            `;

        return;
    }


    // Show maximum 5 questions
    items.slice(0, 5).forEach(
        (item, index) => {

            const question =
                typeof item === "object"
                    ? item.question ||
                      item.text ||
                      ""
                    : String(item);


            const answer =
                typeof item === "object"
                    ? item.answer || ""
                    : "";


            const card =
                document.createElement("div");

            card.className = "question";


            card.innerHTML = `

                <div class="num">
                    QUESTION 0${index + 1}
                </div>

                <h3>
                    ${escapeHTML(question)}
                </h3>

                ${
                    answer
                        ? `
                        <div class="ans">
                            <b>Pramaan AI:</b>
                            ${escapeHTML(answer)}
                        </div>
                        `
                        : ""
                }

            `;


            card.addEventListener(
                "click",
                () => {
                    const questionInput = document.getElementById("question");
                    questionInput.value = question;
                    questionInput.focus();
                    document.getElementById("ask").scrollIntoView({ behavior: "smooth", block: "center" });
                }
            );


            container.appendChild(card);

        }
    );
}



/* =========================================================
   ASK PRAMAAN AI
   ========================================================= */

async function askQuestion() {

    const input =
        document.getElementById("question");

    const button =
        document.getElementById("ask");

    const answerBox =
        document.getElementById("answer");

    const answerText =
        document.getElementById("answerText");


    const question =
        input.value.trim();


    if (!question) {

        alert(
            "Please enter a question first."
        );

        return;
    }


    button.disabled = true;

    button.textContent =
        "Thinking...";


    try {

        /*
            Backend endpoint:

            POST /ask

            Request:

            {
                "question":
                "What happens if I terminate early?"
            }

            Response:

            {
                "answer":
                "According to the contract..."
            }
        */


        const response =
            await fetch(
                `${API_URL}/ask`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({
                        question: question
                    })
                }
            );


        if (!response.ok) {

            throw new Error(
                `Server error: ${response.status}`
            );

        }


        const data =
            await response.json();


        answerText.textContent =
            data.answer ||
            data.response ||
            data.result ||
            "No answer returned.";


        answerBox.classList.remove(
            "hidden"
        );


    } catch (error) {

        console.error(
            "Ask AI Error:",
            error
        );


        answerText.textContent =
            "The /ask backend is not connected yet. Once Gemini Q&A is connected, the answer will appear here.";


        answerBox.classList.remove(
            "hidden"
        );

    } finally {

        button.disabled = false;

        button.textContent =
            "Ask Pramaan AI →";

    }

}



/* =========================================================
   VOICE INPUT
   ========================================================= */

function setupVoice() {

    const button =
        document.getElementById("voice");


    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;


    if (!SpeechRecognition) {

        button.addEventListener(
            "click",
            () => {

                alert(
                    "Voice input is not supported in this browser."
                );

            }
        );

        return;
    }


    const recognition =
        new SpeechRecognition();


    recognition.lang = "en-IN";

    recognition.continuous = false;

    recognition.interimResults = true;


    recognition.onstart = () => {

        button.classList.add(
            "listening"
        );

        button.textContent =
            "🔴 Listening...";

    };


    recognition.onresult = event => {

        let transcript = "";


        for (
            let i = event.resultIndex;
            i < event.results.length;
            i++
        ) {

            transcript +=
                event.results[i][0]
                    .transcript;

        }


        document.getElementById(
            "question"
        ).value = transcript;

    };


    recognition.onerror = event => {

        console.error(
            "Voice error:",
            event.error
        );

    };


    recognition.onend = () => {

        button.classList.remove(
            "listening"
        );

        button.textContent =
            "🎤 Voice";

    };


    button.addEventListener(
        "click",
        () => {

            try {

                recognition.start();

            } catch (error) {

                console.log(
                    "Voice recognition already active."
                );

            }

        }
    );

}



/* =========================================================
   RISK HELPERS
   ========================================================= */

function getRiskLevel(score) {

    if (score >= 70) {
        return "High";
    }

    if (score >= 40) {
        return "Medium";
    }

    return "Low";
}


function getRiskColor(level) {

    const value =
        String(level).toLowerCase();


    if (
        value.includes("high")
    ) {

        return "#dc2626";

    }


    if (
        value.includes("medium")
    ) {

        return "#d97706";

    }


    return "#16a34a";
}


function getRiskDescription(level) {

    const value =
        String(level).toLowerCase();


    if (
        value.includes("high")
    ) {

        return "Several clauses may require careful review before signing.";

    }


    if (
        value.includes("medium")
    ) {

        return "Some clauses deserve additional attention before signing.";

    }


    return "No major risk indicators were identified by the analysis.";
}



/* =========================================================
   UTILITY FUNCTIONS
   ========================================================= */

function setText(id, value) {

    const element =
        document.getElementById(id);

    if (element) {

        element.textContent = value;

    }
}


function escapeHTML(value) {

    return String(value)

        .replaceAll(
            "&",
            "&amp;"
        )

        .replaceAll(
            "<",
            "&lt;"
        )

        .replaceAll(
            ">",
            "&gt;"
        )

        .replaceAll(
            '"',
            "&quot;"
        )

        .replaceAll(
            "'",
            "&#039;"
        );
}



/* =========================================================
   NEW ANALYSIS
   ========================================================= */

function newAnalysis() {

    localStorage.removeItem(
        "pramaanGeminiResult"
    );

    localStorage.removeItem(
        "pramaanContractName"
    );

    localStorage.removeItem(
        "pramaanTextFile"
    );

    window.location.href =
        "index.html";
}



/* =========================================================
   DEMO DATA
   =========================================================

   This lets you see the complete UI
   before Gemini is connected.

   Later, this can be removed.
*/

function demoData() {

    return {

        file_name:
            "Sample_Employment_Contract.pdf",


        summary:
            "This agreement defines responsibilities, compensation, confidentiality and termination conditions. Several provisions require attention, particularly notice requirements, confidentiality and possible financial consequences.",


        risk_score: 68,

        risk_level: "Medium",


        risks: [

            "Broad confidentiality obligation.",

            "Advance notice may be required for termination.",

            "Some obligations may continue after termination."

        ],


        obligations: [

            "Maintain confidentiality.",

            "Perform agreed responsibilities.",

            "Follow the required notice conditions."

        ],


        important_clauses: [

            "Confidentiality and non-disclosure",

            "Termination and notice period",

            "Compensation and payment terms"

        ],


        financial_risks: [

            "Review deductions, penalties and additional charges."

        ],


        termination_risks: [

            "Early termination may require written notice.",

            "Post-termination obligations may apply."

        ],


        liability_risks: [

            "Breach of specified responsibilities may create liability."

        ],


        key_deadlines: [

            {

                date: "30 Days",

                title:
                    "Termination Notice",

                detail:
                    "Written notice may be required."

            },

            {

                date: "Monthly",

                title:
                    "Payment Cycle",

                detail:
                    "Review the payment schedule."

            },

            {

                date: "After Termination",

                title:
                    "Confidentiality",

                detail:
                    "Some confidentiality duties may continue."

            }

        ],


        recommended_questions: [

            {

                question:
                    "What happens if I terminate this contract early?",

                answer:
                    "The agreement may require advance notice and certain obligations may continue."

            },

            {

                question:
                    "What are my main obligations?",

                answer:
                    "The main duties include performing agreed responsibilities and maintaining confidentiality."

            },

            {

                question:
                    "Are there any financial penalties?",

                answer:
                    "Review the agreement for deductions, penalties or additional charges."

            },

            {

                question:
                    "What is the termination notice period?",

                answer:
                    "Check the termination clause for the exact applicable notice period."

            },

            {

                question:
                    "Which clause should I be most careful about?",

                answer:
                    "Confidentiality, termination and financial clauses deserve close attention."

            }

        ]

    };

}