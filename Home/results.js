/* =========================================================
   PRAMAAN AI - RESULTS ENGINE
========================================================= */

"use strict";


/* =========================================================
   GLOBAL DATA
========================================================= */

let analysisData = null;
let contractName = "Contract";

let speechStarted = false;

let recognition = null;
let isListening = false;


/* =========================================================
   DOM READY
========================================================= */

document.addEventListener("DOMContentLoaded", () => {

    loadAnalysis();

    setupAskSystem();

    setupVoiceRecognition();

    setupReplayButton();

    setupRevealAnimations();

});


/* =========================================================
   LOAD GEMINI ANALYSIS
========================================================= */

function loadAnalysis() {

    const storedResult =
        localStorage.getItem("pramaanGeminiResult");

    const storedName =
        localStorage.getItem("pramaanContractName");


    /* Contract name */

    if (storedName) {
        contractName = storedName;

        const nameElement =
            document.getElementById("contractName");

        if (nameElement) {
            nameElement.textContent = contractName;
        }
    }


    /* No analysis */

    if (!storedResult) {

        showNoAnalysis();

        return;
    }


    try {

        analysisData =
            JSON.parse(storedResult);

    } catch (error) {

        console.error(
            "[PRAMAAN] Failed to parse stored analysis:",
            error
        );

        showNoAnalysis();

        return;
    }


    console.log(
        "[PRAMAAN] Analysis loaded:",
        analysisData
    );


    renderAnalysis(analysisData);


    /*
       Start voice after the page has visually loaded.
       Small delay makes the experience feel intentional.
    */

    setTimeout(() => {

        speakAnalysis();

    }, 900);
}


/* =========================================================
   NO DATA
========================================================= */

function showNoAnalysis() {

    const summary =
        document.getElementById("summaryText");

    if (summary) {

        summary.textContent =
            "No contract analysis found. Please upload a contract first.";
    }

}


/* =========================================================
   MAIN RENDER
========================================================= */

function renderAnalysis(data) {

    renderSummary(data);

    renderRisk(data);

    renderInsights(data);

    renderDeadlines(data);

    renderQuestions(data);

}


/* =========================================================
   SUMMARY
========================================================= */

function renderSummary(data) {

    const element =
        document.getElementById("summaryText");

    if (!element) {
        return;
    }


    element.textContent =
        cleanText(
            data.summary ||
            "No executive summary was provided."
        );
}


/* =========================================================
   RISK SCORE
========================================================= */

function renderRisk(data) {

    const scoreElement =
        document.getElementById("riskScore");

    const levelElement =
        document.getElementById("riskLevel");

    const descriptionElement =
        document.getElementById("riskDescription");

    const ring =
        document.getElementById("riskRing");


    let score =
        Number(data.risk_score);


    if (
        Number.isNaN(score) ||
        score < 0
    ) {
        score = 0;
    }


    score = Math.min(100, score);


    const level =
        cleanText(
            data.risk_level ||
            getRiskLevel(score)
        );


    if (scoreElement) {
        scoreElement.textContent =
            Math.round(score);
    }


    if (levelElement) {

        levelElement.textContent =
            level.toUpperCase();

        applyRiskLevelStyle(
            levelElement,
            level
        );
    }


    if (descriptionElement) {

        descriptionElement.textContent =
            getRiskDescription(
                score,
                level
            );
    }


    /*
       Animate ring after render
    */

    if (ring) {

        setTimeout(() => {

            const degrees =
                score * 3.6;

            ring.style.background =
                `conic-gradient(
                    #4f46e5 0deg,
                    #4f46e5 ${degrees}deg,
                    #e8edf5 ${degrees}deg,
                    #e8edf5 360deg
                )`;

        }, 250);
    }

}


/* =========================================================
   RISK HELPERS
========================================================= */

function getRiskLevel(score) {

    if (score >= 75) {
        return "High";
    }

    if (score >= 40) {
        return "Medium";
    }

    return "Low";
}


function getRiskDescription(score, level) {

    const normalized =
        String(level).toLowerCase();


    if (normalized.includes("high")) {

        return "Several clauses may require careful review before signing.";
    }


    if (normalized.includes("medium")) {

        return "Some clauses deserve additional attention before signing.";
    }


    if (normalized.includes("low")) {

        return "The contract shows relatively limited risk, but important clauses should still be reviewed.";
    }


    return `Contract risk score: ${score}/100.`;
}


function applyRiskLevelStyle(element, level) {

    const normalized =
        String(level).toLowerCase();


    if (normalized.includes("high")) {

        element.style.background = "#fee2e2";
        element.style.color = "#b91c1c";

    } else if (normalized.includes("low")) {

        element.style.background = "#dcfce7";
        element.style.color = "#15803d";

    } else {

        element.style.background = "#fff7ed";
        element.style.color = "#b45309";
    }

}


/* =========================================================
   DETAILED FINDINGS
========================================================= */

function renderInsights(data) {

    /*
       Exactly FOUR categories.
    */

    renderList(
        "risksList",
        data.risks
    );

    renderList(
        "financialList",
        data.financial_risks
    );

    renderList(
        "clausesList",
        data.important_clauses
    );

    renderList(
        "obligationsList",
        data.obligations
    );

}


/* =========================================================
   GENERIC LIST RENDERER
========================================================= */

function renderList(elementId, items) {

    const container =
        document.getElementById(elementId);

    if (!container) {
        return;
    }


    container.innerHTML = "";


    if (
        !Array.isArray(items) ||
        items.length === 0
    ) {

        const empty =
            document.createElement("div");

        empty.className = "empty";

        empty.textContent =
            "No specific findings identified.";

        container.appendChild(empty);

        return;
    }


    items.forEach((item, index) => {

        const div =
            document.createElement("div");

        div.className = "item";

        /*
           Delay creates subtle staggered animation.
        */

        div.style.animation =
            `revealUp 0.4s ease ${index * 0.06}s both`;

        div.textContent =
            cleanText(
                typeof item === "string"
                    ? item
                    : JSON.stringify(item)
            );

        container.appendChild(div);

    });

}


/* =========================================================
   DEADLINES
========================================================= */

function renderDeadlines(data) {

    const container =
        document.getElementById("deadlinesList");

    if (!container) {
        return;
    }


    container.innerHTML = "";


    if (
        !Array.isArray(data.key_deadlines) ||
        data.key_deadlines.length === 0
    ) {

        container.innerHTML =
            `
            <div class="deadline">
                <div class="date">NO DATES</div>
                <h3>No key deadlines detected</h3>
                <p>Pramaan AI could not identify specific deadlines.</p>
            </div>
            `;

        return;
    }


    data.key_deadlines.forEach(
        (deadline, index) => {

            const parsed =
                parseDeadline(
                    deadline
                );


            const card =
                document.createElement("article");

            card.className =
                "deadline";

            card.style.animation =
                `revealUp 0.45s ease ${index * 0.07}s both`;


            card.innerHTML =
                `
                <div class="date">
                    ${escapeHTML(parsed.date)}
                </div>

                <h3>
                    ${escapeHTML(parsed.title)}
                </h3>

                <p>
                    ${escapeHTML(parsed.description)}
                </p>
                `;


            container.appendChild(card);

        }
    );

}


/* =========================================================
   DEADLINE PARSER
========================================================= */

function parseDeadline(text) {

    const clean =
        cleanText(text);


    /*
       Gemini often returns:

       "Invoice Payment: Within 30 days from invoice date..."
    */


    const colon =
        clean.indexOf(":");


    if (colon !== -1) {

        return {

            date:
                clean.substring(
                    colon + 1
                ).trim(),

            title:
                clean.substring(
                    0,
                    colon
                ).trim(),

            description:
                clean

        };

    }


    return {

        date: "IMPORTANT",

        title: clean.substring(
            0,
            55
        ),

        description: clean

    };

}


/* =========================================================
   RECOMMENDED QUESTIONS
========================================================= */

function renderQuestions(data) {

    const container =
        document.getElementById(
            "questionsList"
        );

    if (!container) {
        return;
    }


    container.innerHTML = "";


    const questions =
        Array.isArray(
            data.recommended_questions
        )
            ? data.recommended_questions
            : [];


    if (questions.length === 0) {

        container.innerHTML =
            `
            <div class="question">
                <div class="num">01</div>
                <h3>No recommended questions available.</h3>
                <div class="ans">
                    Ask Pramaan AI your own question below.
                </div>
            </div>
            `;

        return;
    }


    /*
       Show maximum 5.
    */

    questions
        .slice(0, 5)
        .forEach(
            (entry, index) => {

                const question =
                    typeof entry === "string"
                        ? entry
                        : entry.question || "";

                const answer =
                    typeof entry === "object"
                        ? entry.answer || ""
                        : "";


                const card =
                    document.createElement("article");

                card.className =
                    "question";


                card.innerHTML =
                    `
                    <div class="num">
                        QUESTION ${String(
                            index + 1
                        ).padStart(2, "0")}
                    </div>

                    <h3>
                        ${escapeHTML(
                            cleanText(question)
                        )}
                    </h3>

                    ${
                        answer
                            ? `
                            <div class="ans">
                                <strong>Pramaan AI:</strong>
                                ${escapeHTML(
                                    cleanText(answer)
                                )}
                            </div>
                            `
                            : ""
                    }
                    `;


                /*
                   Clicking a question fills
                   the Ask AI box.
                */

                card.addEventListener(
                    "click",
                    () => {

                        const input =
                            document.getElementById(
                                "questionInput"
                            );

                        if (input) {

                            input.value =
                                cleanText(
                                    question
                                );

                            input.focus();

                            document
                                .getElementById(
                                    "askSection"
                                )
                                ?.scrollIntoView({
                                    behavior: "smooth",
                                    block: "center"
                                });

                        }

                    }
                );


                container.appendChild(card);

            }
        );

}


/* =========================================================
   ASK SYSTEM
========================================================= */

function setupAskSystem() {

    const askButton =
        document.getElementById("askBtn");

    const input =
        document.getElementById(
            "questionInput"
        );


    if (!askButton || !input) {
        return;
    }


    askButton.addEventListener(
        "click",
        askQuestion
    );


    input.addEventListener(
        "keydown",
        event => {

            if (
                event.key === "Enter" &&
                !event.shiftKey
            ) {

                event.preventDefault();

                askQuestion();

            }

        }
    );

}


/* =========================================================
   ASK BACKEND
========================================================= */

async function askQuestion() {

    const input =
        document.getElementById(
            "questionInput"
        );

    const askButton =
        document.getElementById(
            "askBtn"
        );

    const answerBox =
        document.getElementById(
            "answerBox"
        );

    const answerText =
        document.getElementById(
            "answerText"
        );


    if (!input) {
        return;
    }


    const question =
        input.value.trim();


    if (!question) {

        input.focus();

        return;
    }


    /*
       Backend receives:
       {
           question: "..."
       }

       The existing backend uses the
       OCR contract text.
    */


    askButton.disabled = true;

    askButton.textContent =
        "Thinking...";


    answerBox.classList.remove(
        "hidden"
    );


    answerText.textContent =
        "Pramaan AI is analyzing your contract...";


    try {

        const response =
            await fetch(
                "http://127.0.0.1:8000/ask",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({
                        question:
                            question,

                        filename:
                            contractName
                    })
                }
            );


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                data.message ||
                "Question request failed."
            );

        }


        const answer =
            data.answer ||
            data.response ||
            data.result ||
            "No answer was returned.";


        answerText.textContent =
            cleanText(answer);


        /*
           Optional voice answer.
        */

        speakText(
            cleanText(answer)
        );


    } catch (error) {

        console.error(
            "[PRAMAAN] Ask error:",
            error
        );


        answerText.textContent =
            "Unable to get an answer right now. Please make sure the Pramaan AI backend is running.";

    } finally {

        askButton.disabled = false;

        askButton.textContent =
            "Ask Pramaan AI →";

    }

}


/* =========================================================
   VOICE RECOGNITION
========================================================= */

function setupVoiceRecognition() {

    const voiceButton =
        document.getElementById(
            "voiceBtn"
        );


    if (!voiceButton) {
        return;
    }


    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;


    if (!SpeechRecognition) {

        voiceButton.title =
            "Voice input is not supported in this browser.";

        voiceButton.addEventListener(
            "click",
            () => {

                alert(
                    "Voice input is not supported in this browser. Please use Google Chrome."
                );

            }
        );

        return;
    }


    recognition =
        new SpeechRecognition();


    recognition.lang =
        "en-IN";

    recognition.continuous =
        false;

    recognition.interimResults =
        false;


    voiceButton.addEventListener(
        "click",
        () => {

            if (isListening) {

                recognition.stop();

                return;
            }


            try {

                recognition.start();

            } catch (error) {

                console.log(
                    "[PRAMAAN] Recognition:",
                    error
                );

            }

        }
    );


    recognition.onstart = () => {

        isListening = true;

        voiceButton.classList.add(
            "listening"
        );

        voiceButton.textContent =
            "🔴 Listening...";

    };


    recognition.onresult =
        event => {

            const transcript =
                event.results[0][0]
                    .transcript;


            const input =
                document.getElementById(
                    "questionInput"
                );


            if (input) {

                input.value =
                    transcript;

                input.focus();

            }

        };


    recognition.onerror =
        event => {

            console.error(
                "[PRAMAAN] Voice error:",
                event.error
            );

        };


    recognition.onend = () => {

        isListening = false;

        voiceButton.classList.remove(
            "listening"
        );

        voiceButton.textContent =
            "🎤 Voice";

    };

}


/* =========================================================
   AUTOMATIC RESULT VOICE
========================================================= */

function setupReplayButton() {

    const button =
        document.getElementById(
            "replayVoiceBtn"
        );


    if (!button) {
        return;
    }


    button.addEventListener(
        "click",
        () => {

            if (
                "speechSynthesis" in window &&
                (
                    window.speechSynthesis.speaking ||
                    window.speechSynthesis.pending
                )
            ) {

                window.speechSynthesis.cancel();
                button.textContent = "🔊 Listen";

                return;
            }

            speakAnalysis();

        }
    );

}


/* =========================================================
   READ SCORE + SUMMARY
========================================================= */

function speakAnalysis() {

    if (!analysisData) {
        return;
    }


    if (
        !("speechSynthesis" in window)
    ) {

        console.log(
            "[PRAMAAN] Speech synthesis not supported."
        );

        return;
    }


    /*
       Cancel anything already speaking.
    */

    window.speechSynthesis.cancel();


    const score =
        Number(
            analysisData.risk_score
        ) || 0;


    const level =
        cleanText(
            analysisData.risk_level ||
            getRiskLevel(score)
        );


    const summary =
        cleanText(
            analysisData.summary ||
            "No executive summary available."
        );


    const speechText =
        `Pramaan AI contract analysis.

        The overall contract risk score is
        ${Math.round(score)} out of 100.

        The risk level is ${level}.

        AI executive summary.

        ${summary}`;


    speakText(
        speechText,
        true
    );

}


/* =========================================================
   SPEECH ENGINE
========================================================= */

function speakText(text, analysis = false) {

    if (
        !("speechSynthesis" in window)
    ) {
        return;
    }


    window.speechSynthesis.cancel();


    const utterance =
        new SpeechSynthesisUtterance(
            text
        );


    /*
       Indian English is preferable
       for the application.
    */

    utterance.lang =
        "en-IN";

    utterance.rate =
        analysis ? 0.9 : 0.95;

    utterance.pitch =
        1;

    utterance.volume =
        1;


    /*
       Try to select an English voice.
    */

    const voices =
        window.speechSynthesis
            .getVoices();


    const preferredVoice =
        voices.find(
            voice =>
                voice.lang
                    .toLowerCase()
                    .includes("en-in")
        ) ||
        voices.find(
            voice =>
                voice.lang
                    .toLowerCase()
                    .startsWith("en")
        );


    if (preferredVoice) {

        utterance.voice =
            preferredVoice;

    }


    utterance.onstart =
        () => {

            speechStarted = true;

            const button =
                document.getElementById(
                    "replayVoiceBtn"
                );

            if (button) {
                button.textContent = "🔇 Stop";
            }

        };


    utterance.onend =
        () => {

            speechStarted = false;

            const button =
                document.getElementById(
                    "replayVoiceBtn"
                );

            if (button) {
                button.textContent = "🔊 Listen";
            }

        };


    window.speechSynthesis.speak(
        utterance
    );

}


/* =========================================================
   HOME
========================================================= */

function goToHome() {

    /*
       We intentionally do NOT clear the
       analysis here.

       This keeps the current analysis available
       if the user returns to results.
    */

    window.location.href =
        "index.html";

}


/* =========================================================
   TEXT CLEANING
========================================================= */

function cleanText(value) {

    if (
        value === null ||
        value === undefined
    ) {
        return "";
    }


    return String(value)

        /*
           Remove markdown bold.
        */
        .replace(/\*\*(.*?)\*\*/g, "$1")

        /*
           Remove markdown heading markers.
        */
        .replace(/^#{1,6}\s*/gm, "")

        /*
           Remove unnecessary bullets.
        */
        .replace(/^\s*[-•]\s*/gm, "")

        .trim();
}


/* =========================================================
   HTML ESCAPING
========================================================= */

function escapeHTML(value) {

    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

}


/* =========================================================
   PAGE ANIMATION
========================================================= */

function setupRevealAnimations() {

    const elements =
        document.querySelectorAll(
            ".reveal"
        );


    elements.forEach(
        (element, index) => {

            element.style.animationDelay =
                `${Math.min(index * 0.06, 0.5)}s`;

        }
    );

}


/* =========================================================
   SPEECH VOICE LOADING
========================================================= */

if (
    "speechSynthesis" in window
) {

    window.speechSynthesis
        .onvoiceschanged = () => {

            /*
               Browser voices may load after
               DOMContentLoaded.

               We intentionally don't start
               speech here. The analysis loader
               handles that.
            */

        };

}