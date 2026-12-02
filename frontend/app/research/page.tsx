"use client";
import Link from "next/link";
import { PageTitle } from "@/components/ui";

// Research hub (GRAM, 2026-12-01): everything the big services offer, in one place.
const TOOLS = [
  ["/search", "Search", "Cases, statutes, regulations, rules, forms and more, by jurisdiction and kind."],
  ["/tools", "Citation checker", "Paste a brief: every citation checked against the library, quotations verified, table of authorities built."],
  ["/survey", "50-state survey", "One search, best matches from every state side by side."],
  ["/topics", "Topic index", "Browse the law by subject, with each case's point of law in plain words."],
  ["/judges", "Judges", "Who the judge is, what they have written, and public financial disclosures."],
  ["/dockets", "Dockets", "Follow a case's filings and get alerts when something new is filed."],
  ["/alerts", "My alerts", "New cases citing a case you follow, new results for a saved search, new docket filings."],
  ["/notes", "My notes", "Your highlights and notes on every document, by folder."],
  ["/guides", "Step-by-step guides", "Plain-language walk-throughs for common filings, by state."],
  ["/resources", "Resources", "E-filing, courthouses, fee waivers, local rules, jury instructions, founding documents, FOIA."],
  ["/education", "Learn", "Podcasts from every side, free courses and landmark cases."],
];

export default function Research() {
  return (
    <div className="space-y-4">
      <PageTitle>Research</PageTitle>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {TOOLS.map(([href, title, desc]) => (
          <Link key={href} href={href} className="card block hover:border-gold">
            <strong className="text-navy">{title}</strong>
            <span className="block text-sm mt-1">{desc}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
