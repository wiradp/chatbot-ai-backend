// import { GoogleGenerativeAI } from "@google/generative-ai";

// const genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);
// const model = genAI.getGenerativeModel({ model: "gemini-1.5-flash" });

// function extractJson(text) {
//   const match = text.match(/```json\s*([\s\S]*?)\s*```/);
//   if (match && match[1]) return match[1];
//   const startIndex = text.indexOf("{");
//   const endIndex = text.lastIndexOf("}");
//   if (startIndex !== -1 && endIndex !== -1 && endIndex > startIndex)
//     return text.substring(startIndex, endIndex + 1);
//   return text;
// }

// export async function handler(event, context) {
//   // --- CORS Headers ---
//   const allowedOrigins = [
//     "https://wiradp.github.io",
//     "http://localhost:5500",
//     "http://127.0.0.1:5500",
//     "http://localhost:8888",
//   ];
//   const origin = event.headers.origin || "";
//   const headers = {
//     "Access-Control-Allow-Origin": allowedOrigins.includes(origin)
//       ? origin
//       : "*",
//     "Access-Control-Allow-Headers": "Content-Type",
//     "Access-Control-Allow-Methods": "POST, OPTIONS",
//   };

//   if (event.httpMethod === "OPTIONS") {
//     return { statusCode: 204, headers };
//   }

//   if (event.httpMethod !== "POST") {
//     return {
//       statusCode: 405,
//       headers,
//       body: JSON.stringify({ error: "Method Not Allowed" }),
//     };
//   }

//   let text;
//   try {
//     const body = JSON.parse(event.body);
//     text = body.text;
//   } catch (e) {
//     return {
//       statusCode: 400,
//       headers,
//       body: JSON.stringify({ error: "Invalid JSON body." }),
//     };
//   }

//   if (!text) {
//     return {
//       statusCode: 400,
//       headers,
//       body: JSON.stringify({ error: "Text for analysis is required." }),
//     };
//   }

//   const prompt = `Analyze the following text. Your response MUST be a single, valid JSON object and nothing else. Do not use markdown formatting like \`\`\`json.
// The JSON object must have these exact English keys: "category", "confidence", "sentiment", "explanation", "risk_indicators", "language".
// The values for "explanation" and "risk_indicators" should be in the same language as the input text.
// The value for "category" must be one of: "Scam", "Online Gambling", "Hoax", "Safe".
// The value for "confidence" must be one of: "LOW", "MEDIUM", "HIGH".
// The value for "sentiment" must be one of: "Positive", "Negative", "Neutral".
// The value for "language" must be the detected language name in English.

// Text to analyze:
// \`\`\`
// ${text}
// \`\`\`
// `;

//   try {
//     const result = await model.generateContent(prompt);
//     const response = await result.response;
//     let rawText = response.text();

//     const cleanedText = extractJson(rawText);
//     const sanitizedJsonString = cleanedText.replace(/\n|\r/g, "");
//     let parsedJson = JSON.parse(sanitizedJsonString);

//     const normalizedData = {
//       category: parsedJson.category || parsedJson.kategori || "Unknown",
//       confidence: parsedJson.confidence || "N/A",
//       sentiment: parsedJson.sentiment || "N/A",
//       explanation:
//         parsedJson.explanation ||
//         parsedJson.penjelasan ||
//         "No explanation provided.",
//       risk_indicators:
//         parsedJson.risk_indicators || parsedJson.indikator_bahaya || [],
//       language: parsedJson.language || "Unknown",
//     };

//     return {
//       statusCode: 200,
//       headers,
//       body: JSON.stringify(normalizedData),
//     };
//   } catch (error) {
//     console.error(
//       "Error calling Gemini API or parsing response:",
//       JSON.stringify(error, null, 2)
//     );
//     return {
//       statusCode: 500,
//       headers,
//       body: JSON.stringify({
//         error: "AI response format error. Please try again later.",
//         stack: error.stack,
//       }),
//     };
//   }
// }

// import { GoogleGenerativeAI } from "@google/generative-ai";

// const genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);
// const model = genAI.getGenerativeModel({ model: "gemini-2.5-flash" });

// export async function handler(event) {
//   const headers = {
//     "Access-Control-Allow-Origin": "*",
//     "Access-Control-Allow-Headers": "Content-Type",
//     "Access-Control-Allow-Methods": "POST, OPTIONS",
//   };

//   if (event.httpMethod === "OPTIONS") {
//     return { statusCode: 204, headers };
//   }

//   if (event.httpMethod !== "POST") {
//     return {
//       statusCode: 405,
//       headers,
//       body: JSON.stringify({ error: "Method Not Allowed" }),
//     };
//   }

//   try {
//     const { text } = JSON.parse(event.body);

//     const prompt =
//       `Analyze the following message. Your primary goal is to determine if it is a "Hoax", "Scam", "Online Gambling", or "Safe".
// You MUST return a single, valid JSON object and nothing else. Do not use markdown formatting like \`\`\`json.
// The JSON object must have these exact keys: "category", "confidence", "sentiment", "explanation", "risk_indicators", "language".

// - "category": Must be one of "Hoax", "Scam", "Online Gambling", or "Safe".
// - "confidence": Must be one of "LOW", "MEDIUM", "HIGH".
// - "sentiment": Must be one of "Positive", "Negative", "Neutral".
// - "explanation": A 1-2 sentence explanation in the same language as the input text.
// - "risk_indicators": An array of strings listing warning signs. If the category is "Safe", this MUST be an empty array [].
// - "language": The detected language name in the same language as the input text.

// Text to analyze:
// ${text}`.trim();

//     const result = await model.generateContent(prompt);
//     const response = await result.response;
//     const rawText = await response.text();

//     let jsonString = rawText.trim();
//     if (jsonString.startsWith("```")) {
//       jsonString = jsonString
//         .replace(/```[a-z]*\n?/gi, "")
//         .replace(/```$/, "")
//         .trim();
//     }

//     // Parse the JSON string from the AI to validate and normalize it.
//     let data;
//     try {
//       data = JSON.parse(jsonString);
//     } catch (parseError) {
//       console.error("Failed to parse AI response as JSON:", jsonString);
//       // Throw an error that will be caught by the main catch block
//       throw new Error("AI returned data in an invalid format.");
//     }

//     return {
//       statusCode: 200,
//       headers,
//       // Always stringify the final object to ensure a valid JSON response body.
//       body: JSON.stringify(data),
//     };
//   } catch (error) {
//     console.error("[❌ Gemini API Error]", error.message);
//     return {
//       statusCode: 500,
//       headers,
//       body: JSON.stringify({
//         error: "AI response format error. Please try again later.",
//       }),
//     };
//   }
// }

import { GoogleGenerativeAI } from "@google/generative-ai";

const genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);
const model = genAI.getGenerativeModel({ model: "gemini-2.5-flash" });

// Fix 3: same limit as the web page (MAX_CHARS in script.js).
const MAX_CHARS = 1000;

// Fix 6: only these sites may call the function from a browser.
const ALLOWED_ORIGINS = [
  "https://wiradp.github.io",
  "http://localhost:5500",
  "http://127.0.0.1:5500",
  "http://localhost:8888",
];

function buildHeaders(origin) {
  const headers = {
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    Vary: "Origin",
  };
  if (ALLOWED_ORIGINS.includes(origin)) {
    headers["Access-Control-Allow-Origin"] = origin;
  }
  return headers;
}

function jsonResponse(statusCode, headers, payload) {
  return { statusCode, headers, body: JSON.stringify(payload) };
}

export async function handler(event) {
  const origin = (event.headers && event.headers.origin) || "";
  const headers = buildHeaders(origin);

  if (event.httpMethod === "OPTIONS") {
    return { statusCode: 204, headers };
  }

  if (event.httpMethod !== "POST") {
    return jsonResponse(405, headers, { error: "Method Not Allowed" });
  }

  // Fix 3: validate the input on the server, not only in the browser.
  let text;
  try {
    text = JSON.parse(event.body).text;
  } catch (e) {
    return jsonResponse(400, headers, { error: "Invalid JSON body." });
  }
  if (typeof text !== "string" || text.trim().length === 0) {
    return jsonResponse(400, headers, { error: "Text for analysis is required." });
  }
  text = text.trim();
  if (text.length > MAX_CHARS) {
    return jsonResponse(400, headers, {
      error: `Text cannot exceed ${MAX_CHARS} characters.`,
    });
  }

  try {
    const prompt =
      `Analyze the following message. Your primary goal is to determine if it is a "Hoax", "Scam", "Online Gambling", or "Safe".
You MUST return a single, valid JSON object and nothing else. Do not use markdown formatting like \`\`\`json.
The JSON object must have these exact keys: "category", "confidence", "sentiment", "explanation", "risk_indicators", "language".

- "category": Must be one of "Hoax", "Scam", "Online Gambling", or "Safe".
- "confidence": Must be one of "LOW", "MEDIUM", "HIGH".
- "sentiment": Must be one of "Positive", "Negative", "Neutral".
- "explanation": A 1-2 sentence explanation in the same language as the input text.
- "risk_indicators": An array of strings listing warning signs. If the category is "Safe", this MUST be an empty array [].
- "language": The detected language name in the same language as the input text.

Text to analyze:
${text}`.trim();

    const result = await model.generateContent(prompt);
    const response = await result.response;
    const rawText = await response.text();

    // Fix 5: record which model version actually answered (never log the text or the key).
    console.log(
      JSON.stringify({
        requested_model: "gemini-2.5-flash",
        model_version: response.modelVersion || "not reported",
      })
    );

    let jsonString = rawText.trim();
    if (jsonString.startsWith("```")) {
      jsonString = jsonString
        .replace(/```[a-z]*\n?/gi, "")
        .replace(/```$/, "")
        .trim();
    }

    let data;
    try {
      data = JSON.parse(jsonString);
    } catch (parseError) {
      console.error("Failed to parse AI response as JSON.");
      throw new Error("AI returned data in an invalid format.");
    }

    return jsonResponse(200, headers, data);
  } catch (error) {
    console.error("[Gemini API Error]", error.message);
    return jsonResponse(500, headers, {
      error: "AI response format error. Please try again later.",
    });
  }
}
