"""
Command-line interface for Resume Screen Agent
"""

import argparse
import json
import sys
from pathlib import Path

from agent import ResumeScreenAgent


def index_resumes_command(args):
    """Index resumes from a directory"""
    agent = ResumeScreenAgent()
    
    print(f"Indexing resumes from: {args.resume_dir}")
    indexed_ids = agent.index_resumes(args.resume_dir, recursive=args.recursive)
    
    print(f"\n✓ Successfully indexed {len(indexed_ids)} resumes")
    return indexed_ids


def screen_command(args):
    """Screen candidates against a job description"""
    agent = ResumeScreenAgent()
    
    # Load job description
    if args.job_description:
        job_description = args.job_description
    elif args.job_file:
        with open(args.job_file, 'r', encoding='utf-8') as f:
            job_description = f.read()
    else:
        print("Error: Either --job_description or --job_file must be provided")
        sys.exit(1)
    
    print("Screening candidates...")
    results = agent.screen_candidates(
        job_description=job_description,
        top_k=args.top_k,
        min_score=args.min_score
    )
    
    # Display results
    print(f"\n{'='*80}")
    print(f"Top {len(results)} Candidates (min score: {args.min_score})")
    print(f"{'='*80}\n")
    
    for i, candidate in enumerate(results, 1):
        print(f"{i}. {candidate['name']}")
        print(f"   Email: {candidate.get('email', 'N/A')}")
        print(f"   Score: {candidate['score']:.2%}")
        print(f"   Breakdown:")
        scores = candidate.get('scores', {})
        print(f"     - Skills: {scores.get('skills', 0):.2%}")
        print(f"     - Experience: {scores.get('experience', 0):.2%}")
        print(f"     - Education: {scores.get('education', 0):.2%}")
        print(f"     - Keywords: {scores.get('keywords', 0):.2%}")
        print(f"     - Semantic: {scores.get('semantic', 0):.2%}")
        
        match_details = candidate.get('match_details', {})
        if match_details.get('matched_skills'):
            print(f"   Matched Skills: {', '.join(match_details['matched_skills'][:5])}")
        
        print()
    
    # Save to file if requested
    if args.output:
        output_data = {
            "job_description": job_description[:200] + "...",
            "total_candidates": len(results),
            "candidates": [
                {
                    "name": c["name"],
                    "email": c.get("email", ""),
                    "score": c["score"],
                    "scores": c.get("scores", {}),
                    "match_details": c.get("match_details", {})
                }
                for c in results
            ]
        }
        
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2)
        
        print(f"Results saved to: {args.output}")


def interactive_command(args):
    """Interactive CLI mode"""
    agent = ResumeScreenAgent()
    
    print("="*80)
    print("AI-Powered Resume Screen Agent - Interactive Mode")
    print("="*80)
    print("\nCommands:")
    print("  index <directory>  - Index resumes from a directory")
    print("  screen <job_desc>  - Screen candidates (or 'screen file <path>' for file)")
    print("  quit/exit          - Exit the program")
    print()
    
    while True:
        try:
            command = input("resume_agent> ").strip()
            
            if not command:
                continue
            
            if command.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break
            
            parts = command.split(None, 1)
            cmd = parts[0].lower()
            
            if cmd == 'index' and len(parts) > 1:
                resume_dir = parts[1]
                if Path(resume_dir).exists():
                    indexed = agent.index_resumes(resume_dir)
                    print(f"✓ Indexed {len(indexed)} resumes\n")
                else:
                    print(f"✗ Directory not found: {resume_dir}\n")
            
            elif cmd == 'screen' and len(parts) > 1:
                job_desc = parts[1]
                
                # Check if it's a file path
                if job_desc.lower().startswith('file '):
                    file_path = job_desc[5:].strip()
                    if Path(file_path).exists():
                        with open(file_path, 'r', encoding='utf-8') as f:
                            job_desc = f.read()
                    else:
                        print(f"✗ File not found: {file_path}\n")
                        continue
                
                results = agent.screen_candidates(job_description=job_desc, top_k=5)
                
                print(f"\nTop {len(results)} Candidates:\n")
                for i, candidate in enumerate(results, 1):
                    print(f"{i}. {candidate['name']} - Score: {candidate['score']:.2%}")
                    print(f"   Email: {candidate.get('email', 'N/A')}")
                    print(f"   Matched Skills: {', '.join(candidate.get('match_details', {}).get('matched_skills', [])[:3])}")
                    print()
            
            else:
                print("Unknown command. Type 'quit' to exit.\n")
        
        except KeyboardInterrupt:
            print("\n\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {str(e)}\n")


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="AI-Powered Resume Screen Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Index command
    index_parser = subparsers.add_parser('index', help='Index resumes from a directory')
    index_parser.add_argument('resume_dir', help='Directory containing resume files')
    index_parser.add_argument('--recursive', '-r', action='store_true', default=True,
                             help='Search subdirectories recursively')
    index_parser.add_argument('--no-recursive', action='store_false', dest='recursive',
                             help='Do not search subdirectories')
    
    # Screen command
    screen_parser = subparsers.add_parser('screen', help='Screen candidates against job description')
    screen_parser.add_argument('--job-description', '-j', help='Job description text')
    screen_parser.add_argument('--job-file', '-f', help='Path to file containing job description')
    screen_parser.add_argument('--top-k', '-k', type=int, default=10,
                              help='Number of top candidates to return (default: 10)')
    screen_parser.add_argument('--min-score', '-m', type=float, default=0.0,
                              help='Minimum score threshold (0-1, default: 0.0)')
    screen_parser.add_argument('--output', '-o', help='Save results to JSON file')
    
    # Interactive command
    interactive_parser = subparsers.add_parser('interactive', help='Start interactive CLI mode')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    try:
        if args.command == 'index':
            index_resumes_command(args)
        elif args.command == 'screen':
            screen_command(args)
        elif args.command == 'interactive':
            interactive_command(args)
    except Exception as e:
        print(f"Error: {str(e)}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
