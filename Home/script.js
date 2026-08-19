// Backend address

const API_URL =
    "http://127.0.0.1:8000";


// Get webpage elements

const fileInput =
    document.getElementById(
        "pdf"
    );


const analyzeButton =
    document.getElementById(
        "analyze"
    );


const agreement =
    document.getElementById(
        "agree"
    );


const statusText =
    document.getElementById(
        "status"
    );


const fileName =
    document.getElementById(
        "filename"
    );

const progressContainer = document.querySelector(".progress-container");
const progressBar = document.getElementById("progressBar");

const loadingSection = document.getElementById("loadingSection");

const pdfPreview = document.getElementById("pdfPreview");

const uploadArea = document.querySelector(".upload-area");


let selectedContractType =
    "Employment";


// --------------------------------
// SELECT CONTRACT TYPE
// --------------------------------

const typeButtons =
    document.querySelectorAll(
        "#types button"
    );


typeButtons.forEach(

    function(button) {

        button.addEventListener(

            "click",

            function() {

                typeButtons.forEach(

                    function(item) {

                        item.classList.remove(
                            "active"
                        );

                    }

                );


                button.classList.add(
                    "active"
                );


                selectedContractType =
                    button.dataset.type;

            }

        );

    }

);


// --------------------------------
// DISPLAY SELECTED FILE
// --------------------------------

fileInput.addEventListener(

    "change",

    function() {

        const file =
            fileInput.files[0];


        if (!file) {

            return;

        }


        fileName.textContent =
            file.name;


        statusText.textContent =
            "PDF selected. Ready for analysis.";

    }

);


// --------------------------------
// ANALYZE CONTRACT
// --------------------------------

analyzeButton.addEventListener(

    "click",

    async function() {

        const file =
            fileInput.files[0];


        // Check PDF

        if (!file) {

            statusText.textContent =
                "Please select a PDF file.";

            return;

        }


        // Check agreement

        if (!agreement.checked) {

            statusText.textContent =
                "Please accept the legal notice.";

            return;

        }


        // Check size

        if (
            file.size >
            20 * 1024 * 1024
        ) {

            statusText.textContent =
                "The PDF must be smaller than 20 MB.";

            return;

        }


        // Disable button

        analyzeButton.disabled =
            true;


        analyzeButton.textContent =
            "Analyzing Contract...";


        statusText.textContent =
            "Pramaan AI is reading the contract...";


        // Create form data

        const formData =
            new FormData();


        formData.append(

            "contract_type",

            selectedContractType

        );


        formData.append(

            "file",

            file

        );


        try {
        
        progressContainer.style.display="block";

let progress=0;

const loader=setInterval(function(){

    progress+=10;

    progressBar.style.width=progress+"%";

    if(progress>=90){

        clearInterval(loader);

    }

},200);

loadingSection.style.display="block";

            // Send PDF to backend

            const response =
                await fetch(

                    API_URL + "/analyze",

                    {

                        method:
                        "POST",

                        body:
                        formData

                    }

                );


            const data =
                await response.json();

//             const analysisPreview =
//     document.getElementById("analysis-preview");

// analysisPreview.style.display = "block";


            if (!response.ok) {

                throw new Error(

                    data.detail
                    ||
                    "Analysis failed."

                );

            }


            // Display results

            displayResults(
                data
            );


            statusText.textContent =
                "Analysis completed successfully.";


        }

        catch (error) {

    loadingSection.style.display = "none";   // <-- Add this line

    statusText.textContent =

        "Error: "
        + error.message +
        ". Check that the backend is running.";

}

       finally {

    progressBar.style.width = "0%";

    progressContainer.style.display = "none";

    analyzeButton.disabled = false;

    analyzeButton.textContent = "Analyze Contract →";

}
    }

);


// --------------------------------
// DISPLAY RESULTS
// --------------------------------

function displayResults(data) {

    progressBar.style.width="100%";

loadingSection.style.display="none";

    const results =
        document.getElementById(
            "results"
        );


    results.classList.remove(
        "hidden"
    );


    document.getElementById(
        "resultmeta"
    ).textContent =

        data.file_name
        +
        " • "
        +
        data.pages
        +
        " pages • "
        +
        data.contract_type;


    document.getElementById(
        "summary"
    ).textContent =

        data.summary;


    document.getElementById(
        "score"
    ).textContent =

        data.risk_score;


    document.getElementById(
        "level"
    ).textContent =

        data.risk_level;


    // Display risks

    const risksContainer =

        document.getElementById(
            "risks"
        );


    risksContainer.innerHTML =
        "";


    data.risks.forEach(

        function(risk) {

            const riskBox =

                document.createElement(
                    "div"
                );


            riskBox.className =
                "item";


            riskBox.innerHTML =

                "<h4>"
                +
                risk.title
                +
                " — "
                +
                risk.severity
                +
                "</h4>"

                +

                "<p>"
                +
                risk.description
                +
                "</p>"

                +

                "<small>"

                +

                "<b>Suggestion:</b> "

                +

                risk.recommendation

                +

                "</small>";


            risksContainer.appendChild(
                riskBox
            );

        }

    );


    // Display obligations

    const obligationsContainer =

        document.getElementById(
            "obligations"
        );


    obligationsContainer.innerHTML =
        "";


    data.obligations.forEach(

        function(obligation) {

            const obligationBox =

                document.createElement(
                    "div"
                );


            obligationBox.className =
                "ob";


            obligationBox.innerHTML =

                "<h4>"
                +
                obligation.name
                +
                "</h4>"

                +

                "<p>"
                +
                obligation.detail
                +
                "</p>";


            obligationsContainer.appendChild(
                obligationBox
            );

        }

    );


    // Scroll to results

    results.scrollIntoView({

        behavior:
        "smooth"

    });

}

// const analysisPreview =
//     document.getElementById("analysis-preview");

// // Hide the sample analysis when the page opens
// analysisPreview.style.display = "none";

// // Show it after a PDF is selected
// fileInput.addEventListener("change", function () {

//     if (fileInput.files.length > 0) {

//         analysisPreview.style.display = "block";

//     }

// });

// ===========================
// DRAG & DROP
// ===========================

uploadArea.addEventListener("dragover", function(e){

    e.preventDefault();

    uploadArea.classList.add("dragover");

});

uploadArea.addEventListener("dragleave", function(){

    uploadArea.classList.remove("dragover");

});

uploadArea.addEventListener("drop", function(e){

    e.preventDefault();

    uploadArea.classList.remove("dragover");

    const files = e.dataTransfer.files;

    if(files.length){

        fileInput.files = files;

        fileName.textContent = files[0].name;

        statusText.textContent = "PDF selected.";

    }

});
// ===========================
// PDF PREVIEW
// ===========================

fileInput.addEventListener("change", function(){

    const file = fileInput.files[0];

    if(!file) return;

    const reader = new FileReader();

    reader.onload = function(){

        const typedarray = new Uint8Array(reader.result);

        pdfjsLib.getDocument(typedarray).promise.then(function(pdf){

            pdf.getPage(1).then(function(page){

                pdfPreview.style.display="block";

                const viewport = page.getViewport({scale:1});

                pdfPreview.height = viewport.height;

                pdfPreview.width = viewport.width;

                const context = pdfPreview.getContext("2d");

                page.render({

                    canvasContext:context,

                    viewport:viewport

                });

            });

        });

    }

    reader.readAsArrayBuffer(file);

});